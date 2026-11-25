package main

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"log/slog"
	"net/http"
	"regexp"
	"strings"
	"time"
	"unicode/utf8"
)

// Asker 是 agent 的介面，測試時換成假的。
type Asker interface {
	Ask(ctx context.Context, customerID, message string) (Reply, error)
}

type Server struct {
	Secret     []byte
	Agent      Asker
	Log        *slog.Logger
	AskTimeout time.Duration
	seen       *dedupe
	now        func() time.Time
}

func NewServer(secret []byte, agent Asker, log *slog.Logger, askTimeout time.Duration) *Server {
	return &Server{Secret: secret, Agent: agent, Log: log, AskTimeout: askTimeout,
		seen: newDedupe(10 * time.Minute), now: time.Now}
}

// TicketEvent 是模擬 CRM 送來的事件：客人在客服單上留了一則訊息。
type TicketEvent struct {
	EventID    string `json:"event_id"`
	CustomerID string `json:"customer_id"`
	Message    string `json:"message"`
}

type TicketResponse struct {
	EventID    string `json:"event_id"`
	CustomerID string `json:"customer_id"`
	Reply
	// Warnings 列出回答和實際動作對不上的地方，CRM 可以據此把單子標給人看
	Warnings []string `json:"warnings"`
}

const (
	maxBodyBytes  = 64 << 10
	maxMessageLen = 2000
)

// customer_id 會放進 agent 的 URL 路徑，只允許安全字元，避免路徑被竄改
var safeID = regexp.MustCompile(`^[A-Za-z0-9_-]{1,64}$`)

func (s *Server) Routes() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, _ *http.Request) { w.Write([]byte("ok")) })
	mux.HandleFunc("POST /webhook/ticket", s.handleTicket)
	return mux
}

func (s *Server) handleTicket(w http.ResponseWriter, r *http.Request) {
	start := s.now()
	body, err := io.ReadAll(http.MaxBytesReader(w, r.Body, maxBodyBytes))
	if err != nil {
		var tooBig *http.MaxBytesError
		if errors.As(err, &tooBig) {
			writeError(w, http.StatusRequestEntityTooLarge, "內容太大")
			return
		}
		writeError(w, http.StatusBadRequest, "讀不到內容")
		return
	}
	// 先驗簽章再解析內容：沒通過驗證的請求，內容一個字都不信
	if err := verify(s.Secret, r.Header.Get("X-Timestamp"), r.Header.Get("X-Signature"), body, s.now()); err != nil {
		s.Log.Warn("簽章驗證失敗", "reason", err.Error(), "remote", r.RemoteAddr)
		writeError(w, http.StatusUnauthorized, err.Error())
		return
	}
	var ev TicketEvent
	if err := json.Unmarshal(body, &ev); err != nil {
		writeError(w, http.StatusBadRequest, "JSON 格式不對")
		return
	}
	if msg := validate(ev); msg != "" {
		writeError(w, http.StatusBadRequest, msg)
		return
	}

	entry, first := s.seen.begin(ev.EventID)
	if !first {
		select {
		case <-entry.done:
		case <-r.Context().Done():
			return
		}
		if entry.status == 0 { // 第一次處理失敗了，請 CRM 晚點重送
			writeError(w, http.StatusServiceUnavailable, "同一個事件剛處理失敗，請稍後重送")
			return
		}
		w.Header().Set("X-Duplicate", "true")
		writeJSON(w, entry.status, entry.result)
		s.Log.Info("重複事件，回上次的結果", "event_id", ev.EventID)
		return
	}

	ctx, cancel := context.WithTimeout(r.Context(), s.AskTimeout)
	defer cancel()
	reply, err := s.Agent.Ask(ctx, ev.CustomerID, ev.Message)
	if err != nil {
		s.seen.abort(ev.EventID, entry)
		s.Log.Error("呼叫 agent 失敗", "event_id", ev.EventID, "error", err.Error())
		status := http.StatusBadGateway
		if errors.Is(err, context.DeadlineExceeded) {
			status = http.StatusGatewayTimeout
		}
		writeError(w, status, "agent 暫時無法處理")
		return
	}

	resp := TicketResponse{EventID: ev.EventID, CustomerID: ev.CustomerID, Reply: reply, Warnings: check(reply)}
	data, _ := json.Marshal(resp)
	s.seen.finish(ev.EventID, entry, http.StatusOK, data)
	writeJSON(w, http.StatusOK, data)
	// 不記訊息內容，只記長度：log 常被很多人看到，客人的原話不該出現在裡面
	s.Log.Info("處理完成", "event_id", ev.EventID, "customer_id", ev.CustomerID,
		"message_chars", utf8.RuneCountInString(ev.Message), "tools", reply.Tools,
		"handed_off", reply.HandedOff, "warnings", resp.Warnings, "ms", s.now().Sub(start).Milliseconds())
}

func validate(ev TicketEvent) string {
	switch {
	case !safeID.MatchString(ev.EventID):
		return "event_id 只能用英數字、底線、連字號，最多 64 字"
	case !safeID.MatchString(ev.CustomerID):
		return "customer_id 只能用英數字、底線、連字號，最多 64 字"
	case strings.TrimSpace(ev.Message) == "":
		return "message 不能是空的"
	case utf8.RuneCountInString(ev.Message) > maxMessageLen:
		return "message 超過 2000 字"
	}
	return ""
}

// 「已轉交」「已經幫您轉接」這類已完成的說法。「需要的話可以幫您轉真人」是提議，不算。
var claimsHandoff = regexp.MustCompile(`已(?:經)?[^。，,.！!？?；;\n]{0,10}轉(?:交|接|給|介)|轉交單號`)

func mentionsTicket(answer string) bool {
	for i := strings.Index(answer, "單號"); i >= 0; {
		if !strings.HasSuffix(answer[:i], "訂") { // 「訂單號碼」不是轉交單號
			return true
		}
		next := strings.Index(answer[i+len("單號"):], "單號")
		if next < 0 {
			break
		}
		i += len("單號") + next
	}
	return false
}

// check 和評測裡的 handoff_claim 同一套規則：嘴上說轉了，就要真的呼叫過轉交工具，單號也要對得上。
func check(r Reply) []string {
	warnings := []string{}
	if !r.HandedOff && (claimsHandoff.MatchString(r.Answer) || mentionsTicket(r.Answer)) {
		warnings = append(warnings, "answer_claims_handoff_without_tool_call")
	}
	if r.HandedOff && r.TicketID != "" && !strings.Contains(r.Answer, r.TicketID) {
		warnings = append(warnings, "answer_missing_ticket_id")
	}
	if r.Answer == "" {
		warnings = append(warnings, "empty_answer")
	}
	return warnings
}

func writeJSON(w http.ResponseWriter, status int, data []byte) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(status)
	w.Write(data)
}

func writeError(w http.ResponseWriter, status int, message string) {
	data, _ := json.Marshal(map[string]string{"error": message})
	writeJSON(w, status, data)
}
