package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"strings"
	"sync"
	"time"
)

// AgentClient 呼叫 ADK api_server：每個客人一個 session，問題送到 /run。
type AgentClient struct {
	BaseURL     string
	App         string
	Token       string                                    // 固定的 token（本機測試用）；本機不需要登入就留空
	TokenSource func(ctx context.Context) (string, error) // 有設就每次向它拿 token（Cloud Run 上用 metadata 服務）
	HTTP        *http.Client
	MaxRetries  int
	Backoff     time.Duration

	mu       sync.Mutex
	sessions map[string]*sessionSlot // customer_id → session
}

// sessionSlot 讓同一個客人同時進來的訊息共用同一次「開 session」，不會開出兩個、把對話拆開。
type sessionSlot struct {
	ready chan struct{}
	id    string
	err   error
}

// Reply 是從 agent 的事件整理出來的結果。
type Reply struct {
	Answer    string   `json:"answer"`
	Tools     []string `json:"tools"`
	HandedOff bool     `json:"handed_off"`
	TicketID  string   `json:"ticket_id,omitempty"`
}

var errSessionGone = errors.New("agent 找不到這個 session")

// errNotProcessed 標記「確定沒有送進 agent 處理」的錯誤：沒開出 session、連不上、被擋在門口（429/503）。
// 只有這種錯誤可以讓上游重送；其他錯誤（逾時、500、讀回應失敗）agent 可能已經開了轉交單，結果不明。
var errNotProcessed = errors.New("請求沒有送進 agent")

// errNoToken：拿不到登入用的 token，請求根本還沒送出。
var errNoToken = errors.New("拿不到呼叫 agent 的 token")

type statusError struct {
	Status int
	Body   string
}

func (e *statusError) Error() string {
	return fmt.Sprintf("agent 回應 HTTP %d：%s", e.Status, e.Body)
}

func NewAgentClient(baseURL, app, token string, timeout time.Duration) *AgentClient {
	return &AgentClient{
		BaseURL: strings.TrimRight(baseURL, "/"), App: app, Token: token,
		HTTP: &http.Client{Timeout: timeout}, MaxRetries: 3, Backoff: 300 * time.Millisecond,
		sessions: map[string]*sessionSlot{},
	}
}

// Ask 把客人的訊息交給 agent。agent 重啟會清掉對話（session 存在記憶體），
// 碰到 session 不存在時開一個新的再問一次（404 代表這次沒有被處理，重問是安全的）。
func (c *AgentClient) Ask(ctx context.Context, customerID, message string) (Reply, error) {
	for attempt := 0; attempt < 2; attempt++ {
		sessionID, err := c.session(ctx, customerID)
		if err != nil {
			return Reply{}, fmt.Errorf("%w：%w", errNotProcessed, err)
		}
		reply, err := c.run(ctx, customerID, sessionID, message)
		if errors.Is(err, errSessionGone) {
			c.forget(customerID, sessionID)
			continue
		}
		return reply, err
	}
	return Reply{}, fmt.Errorf("%w：%w", errNotProcessed, errSessionGone)
}

func (c *AgentClient) session(ctx context.Context, customerID string) (string, error) {
	for {
		c.mu.Lock()
		slot, ok := c.sessions[customerID]
		if !ok {
			slot = &sessionSlot{ready: make(chan struct{})}
			c.sessions[customerID] = slot
			c.mu.Unlock()
			c.create(ctx, customerID, slot)
			return slot.id, slot.err
		}
		c.mu.Unlock()
		select { // 別的請求正在幫這個客人開 session，等它
		case <-slot.ready:
		case <-ctx.Done():
			return "", ctx.Err()
		}
		if slot.err == nil {
			return slot.id, nil
		}
		// 那次開失敗、slot 已經移除，換自己開一次
	}
}

func (c *AgentClient) create(ctx context.Context, customerID string, slot *sessionSlot) {
	defer close(slot.ready)
	var created struct {
		ID string `json:"id"`
	}
	path := fmt.Sprintf("/apps/%s/users/%s/sessions", c.App, customerID)
	// 建 session 沒有副作用，失敗可以放心重試
	err := c.retry(ctx, func() error { return c.post(ctx, path, map[string]any{}, &created) }, isRetryable)
	if err == nil && created.ID == "" {
		err = errors.New("agent 沒有回 session id")
	}
	c.mu.Lock()
	defer c.mu.Unlock()
	if err != nil {
		slot.err = fmt.Errorf("建立 session 失敗：%w", err)
		delete(c.sessions, customerID)
		return
	}
	slot.id = created.ID
}

// forget 只移除還是這個 id 的 session，不會誤刪別的請求剛開好的新 session。
func (c *AgentClient) forget(customerID, sessionID string) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if slot, ok := c.sessions[customerID]; ok && slot.id == sessionID {
		delete(c.sessions, customerID)
	}
}

type event struct {
	Content *struct {
		Parts []struct {
			Text         string `json:"text"`
			Thought      bool   `json:"thought"`
			FunctionCall *struct {
				Name string `json:"name"`
			} `json:"functionCall"`
			FunctionResponse *struct {
				Name     string         `json:"name"`
				Response map[string]any `json:"response"`
			} `json:"functionResponse"`
		} `json:"parts"`
	} `json:"content"`
}

func (c *AgentClient) run(ctx context.Context, customerID, sessionID, message string) (Reply, error) {
	body := map[string]any{
		"appName": c.App, "userId": customerID, "sessionId": sessionID,
		"newMessage": map[string]any{"role": "user", "parts": []map[string]string{{"text": message}}},
	}
	var events []event
	// /run 不是冪等的：agent 可能已經呼叫了轉交工具，重送會再開一張單。
	// 所以只在確定請求沒被處理時重試（連不上、429、503），逾時和 500 不重試。
	err := c.retry(ctx, func() error { return c.post(ctx, "/run", body, &events) }, isSafeToResend)
	if err != nil {
		var se *statusError
		if errors.As(err, &se) && se.Status == http.StatusNotFound && strings.Contains(strings.ToLower(se.Body), "session") {
			return Reply{}, errSessionGone
		}
		if isSafeToResend(err) {
			return Reply{}, fmt.Errorf("%w：%w", errNotProcessed, err)
		}
		return Reply{}, err
	}
	return summarize(events), nil
}

// summarize 和評測的 handoff_claim 用同一個原則：轉交與否只看有沒有真的呼叫工具，不看回答怎麼說。
func summarize(events []event) Reply {
	reply := Reply{Tools: []string{}}
	for _, e := range events {
		if e.Content == nil {
			continue
		}
		for _, p := range e.Content.Parts {
			switch {
			case p.FunctionCall != nil:
				reply.Tools = append(reply.Tools, p.FunctionCall.Name)
				if p.FunctionCall.Name == "handoff_to_human" {
					reply.HandedOff = true
				}
			case p.FunctionResponse != nil:
				if t, ok := p.FunctionResponse.Response["ticket_id"].(string); ok && p.FunctionResponse.Name == "handoff_to_human" {
					reply.TicketID = t
				}
			case p.Text != "" && !p.Thought: // 模型的思考不是給客人看的
				reply.Answer = strings.TrimSpace(p.Text)
			}
		}
	}
	return reply
}

func (c *AgentClient) post(ctx context.Context, path string, body, out any) error {
	data, err := json.Marshal(body)
	if err != nil {
		return err
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, c.BaseURL+path, bytes.NewReader(data))
	if err != nil {
		return err
	}
	req.Header.Set("Content-Type", "application/json")
	token := c.Token
	if c.TokenSource != nil {
		if token, err = c.TokenSource(ctx); err != nil {
			return fmt.Errorf("%w：%w", errNoToken, err)
		}
	}
	if token != "" {
		req.Header.Set("Authorization", "Bearer "+token)
	}
	resp, err := c.HTTP.Do(req)
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	raw, err := io.ReadAll(io.LimitReader(resp.Body, 4<<20))
	if err != nil {
		return err
	}
	if resp.StatusCode >= 300 {
		return &statusError{Status: resp.StatusCode, Body: strings.TrimSpace(string(raw))}
	}
	return json.Unmarshal(raw, out)
}

func (c *AgentClient) retry(ctx context.Context, call func() error, retryable func(error) bool) error {
	var err error
	for attempt := 0; attempt < c.MaxRetries; attempt++ {
		if err = call(); err == nil || !retryable(err) {
			return err
		}
		select {
		case <-ctx.Done():
			return ctx.Err()
		case <-time.After(c.Backoff << attempt):
		}
	}
	return err
}

// isSafeToResend：請求確定沒有送進 agent 處理。
// 429、503 是服務在門口拒收（Cloud Run 沒有空的執行個體時也回這兩個）。
// 502 不算：經過代理時，它也可能代表 agent 處理到一半連線斷了。
func isSafeToResend(err error) bool {
	if errors.Is(err, errNoToken) {
		return true
	}
	var se *statusError
	if errors.As(err, &se) {
		return se.Status == http.StatusServiceUnavailable || se.Status == http.StatusTooManyRequests
	}
	var opErr *net.OpError
	return errors.As(err, &opErr) && opErr.Op == "dial" // 連線都沒建立起來
}

// isRetryable：沒有副作用的請求，暫時性錯誤都可以重試（含逾時和 5xx）。
func isRetryable(err error) bool {
	if isSafeToResend(err) {
		return true
	}
	var se *statusError
	if errors.As(err, &se) {
		return se.Status >= 500
	}
	var netErr net.Error
	return errors.As(err, &netErr) && netErr.Timeout()
}
