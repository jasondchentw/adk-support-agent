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
	BaseURL    string
	App        string
	Token      string // Cloud Run 要求登入時放 ID token；本機留空
	HTTP       *http.Client
	MaxRetries int
	Backoff    time.Duration

	mu       sync.Mutex
	sessions map[string]string // customer_id → session id
}

// Reply 是從 agent 的事件整理出來的結果。
type Reply struct {
	Answer    string   `json:"answer"`
	Tools     []string `json:"tools"`
	HandedOff bool     `json:"handed_off"`
	TicketID  string   `json:"ticket_id,omitempty"`
}

var errSessionGone = errors.New("agent 找不到這個 session")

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
		sessions: map[string]string{},
	}
}

// Ask 把客人的訊息交給 agent。agent 重啟會清掉對話（session 存在記憶體），
// 碰到 session 不存在時開一個新的再問一次。
func (c *AgentClient) Ask(ctx context.Context, customerID, message string) (Reply, error) {
	for attempt := 0; attempt < 2; attempt++ {
		sessionID, err := c.session(ctx, customerID)
		if err != nil {
			return Reply{}, err
		}
		reply, err := c.run(ctx, customerID, sessionID, message)
		if errors.Is(err, errSessionGone) {
			c.forget(customerID)
			continue
		}
		return reply, err
	}
	return Reply{}, errSessionGone
}

func (c *AgentClient) session(ctx context.Context, customerID string) (string, error) {
	c.mu.Lock()
	id, ok := c.sessions[customerID]
	c.mu.Unlock()
	if ok {
		return id, nil
	}
	var created struct {
		ID string `json:"id"`
	}
	path := fmt.Sprintf("/apps/%s/users/%s/sessions", c.App, customerID)
	// 建 session 沒有副作用，失敗可以放心重試
	if err := c.retry(ctx, func() error { return c.post(ctx, path, map[string]any{}, &created) }, isRetryable); err != nil {
		return "", fmt.Errorf("建立 session 失敗：%w", err)
	}
	c.mu.Lock()
	c.sessions[customerID] = created.ID
	c.mu.Unlock()
	return created.ID, nil
}

func (c *AgentClient) forget(customerID string) {
	c.mu.Lock()
	delete(c.sessions, customerID)
	c.mu.Unlock()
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
	// 所以只在確定請求沒被處理時重試（連不上、閘道回 502/503/429），逾時不重試。
	err := c.retry(ctx, func() error { return c.post(ctx, "/run", body, &events) }, isSafeToResend)
	if err != nil {
		var se *statusError
		if errors.As(err, &se) && se.Status == http.StatusNotFound && strings.Contains(strings.ToLower(se.Body), "session") {
			return Reply{}, errSessionGone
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
	if c.Token != "" {
		req.Header.Set("Authorization", "Bearer "+c.Token)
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
func isSafeToResend(err error) bool {
	var se *statusError
	if errors.As(err, &se) {
		return se.Status == http.StatusBadGateway || se.Status == http.StatusServiceUnavailable ||
			se.Status == http.StatusTooManyRequests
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
