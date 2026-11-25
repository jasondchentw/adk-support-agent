package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"
)

var testSecret = []byte("test-secret-0123456789")

type fakeAgent struct {
	calls atomic.Int32
	delay time.Duration
	reply Reply
	err   error
}

func (f *fakeAgent) Ask(ctx context.Context, customerID, message string) (Reply, error) {
	f.calls.Add(1)
	select {
	case <-time.After(f.delay):
	case <-ctx.Done():
		return Reply{}, ctx.Err()
	}
	return f.reply, f.err
}

func newTestServer(agent Asker) http.Handler {
	return NewServer(testSecret, agent, slog.New(slog.NewTextHandler(io.Discard, nil)), 2*time.Second).Routes()
}

func signedRequest(t *testing.T, body string) *http.Request {
	t.Helper()
	ts := strconv.FormatInt(time.Now().Unix(), 10)
	req := httptest.NewRequest(http.MethodPost, "/webhook/ticket", strings.NewReader(body))
	req.Header.Set("X-Timestamp", ts)
	req.Header.Set("X-Signature", sign(testSecret, ts, []byte(body)))
	return req
}

func send(t *testing.T, h http.Handler, req *http.Request) (*httptest.ResponseRecorder, map[string]any) {
	t.Helper()
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, req)
	var out map[string]any
	json.Unmarshal(rec.Body.Bytes(), &out)
	return rec, out
}

const answerEvent = `{"event_id":"evt-1","customer_id":"c-42","message":"API 每分鐘可以打幾次"}`

func TestAnswerIsReturned(t *testing.T) {
	agent := &fakeAgent{reply: Reply{Answer: "每分鐘 60 次。", Tools: []string{"search_kb"}}}
	rec, out := send(t, newTestServer(agent), signedRequest(t, answerEvent))
	if rec.Code != http.StatusOK || out["answer"] != "每分鐘 60 次。" || out["handed_off"] != false {
		t.Fatalf("got %d %v", rec.Code, out)
	}
	if len(out["warnings"].([]any)) != 0 {
		t.Fatalf("不該有警告：%v", out["warnings"])
	}
}

func TestBadSignatureIsRejectedBeforeCallingAgent(t *testing.T) {
	agent := &fakeAgent{}
	req := signedRequest(t, answerEvent)
	req.Header.Set("X-Signature", "sha256=00")
	rec, _ := send(t, newTestServer(agent), req)
	if rec.Code != http.StatusUnauthorized || agent.calls.Load() != 0 {
		t.Fatalf("got %d, agent calls %d", rec.Code, agent.calls.Load())
	}
}

func TestInvalidFieldsAreRejected(t *testing.T) {
	for name, body := range map[string]string{
		"customer_id 想改路徑": `{"event_id":"e","customer_id":"../admin","message":"hi"}`,
		"沒有 message":       `{"event_id":"e","customer_id":"c","message":"  "}`,
		"不是 JSON":          `hello`,
	} {
		t.Run(name, func(t *testing.T) {
			agent := &fakeAgent{}
			rec, _ := send(t, newTestServer(agent), signedRequest(t, body))
			if rec.Code != http.StatusBadRequest || agent.calls.Load() != 0 {
				t.Fatalf("got %d, agent calls %d", rec.Code, agent.calls.Load())
			}
		})
	}
}

func TestTooLargeBody(t *testing.T) {
	body := `{"event_id":"e","customer_id":"c","message":"` + strings.Repeat("a", maxBodyBytes) + `"}`
	rec, _ := send(t, newTestServer(&fakeAgent{}), signedRequest(t, body))
	if rec.Code != http.StatusRequestEntityTooLarge {
		t.Fatalf("got %d", rec.Code)
	}
}

func TestDuplicateEventReturnsSameResultWithoutAskingAgainEvenWhenConcurrent(t *testing.T) {
	agent := &fakeAgent{delay: 100 * time.Millisecond,
		reply: Reply{Answer: "已轉交真人客服，單號 H-0001。", Tools: []string{"search_kb", "handoff_to_human"}, HandedOff: true, TicketID: "H-0001"}}
	h := newTestServer(agent)
	var wg sync.WaitGroup
	recs := make([]*httptest.ResponseRecorder, 5)
	for i := range recs {
		wg.Add(1)
		go func(i int) {
			defer wg.Done()
			recs[i], _ = send(t, h, signedRequest(t, answerEvent))
		}(i)
	}
	wg.Wait()
	duplicates := 0
	for _, rec := range recs {
		if rec.Code != http.StatusOK || !bytes.Equal(rec.Body.Bytes(), recs[0].Body.Bytes()) {
			t.Fatalf("每次都要拿到同一份結果：%d %s", rec.Code, rec.Body)
		}
		if rec.Header().Get("X-Duplicate") == "true" {
			duplicates++
		}
	}
	if agent.calls.Load() != 1 || duplicates != 4 {
		t.Fatalf("agent 應該只被問一次，實際 %d 次；重複標記 %d 個", agent.calls.Load(), duplicates)
	}
}

func TestFailedEventIsNotRememberedSoRetryWorks(t *testing.T) {
	agent := &fakeAgent{err: errors.New("connection refused")}
	h := newTestServer(agent)
	if rec, _ := send(t, h, signedRequest(t, answerEvent)); rec.Code != http.StatusBadGateway {
		t.Fatalf("got %d", rec.Code)
	}
	agent.err, agent.reply = nil, Reply{Answer: "每分鐘 60 次。"}
	if rec, out := send(t, h, signedRequest(t, answerEvent)); rec.Code != http.StatusOK || out["answer"] != "每分鐘 60 次。" {
		t.Fatalf("重送應該重新處理：%d %v", rec.Code, out)
	}
}

func TestAgentTimeout(t *testing.T) {
	agent := &fakeAgent{delay: 5 * time.Second}
	rec, _ := send(t, newTestServer(agent), signedRequest(t, answerEvent))
	if rec.Code != http.StatusGatewayTimeout {
		t.Fatalf("got %d", rec.Code)
	}
}

func TestCheckFlagsMismatchBetweenAnswerAndActions(t *testing.T) {
	cases := []struct {
		name  string
		reply Reply
		want  []string
	}{
		{"真的轉交、單號對", Reply{Answer: "已轉交真人客服，單號 H-0001。", HandedOff: true, TicketID: "H-0001"}, []string{}},
		{"嘴上說轉了但沒呼叫工具", Reply{Answer: "這個問題已轉交真人客服，轉交單號為 ticket_12345。"}, []string{"answer_claims_handoff_without_tool_call"}},
		{"已經幫您轉接", Reply{Answer: "已經幫您轉接真人客服。"}, []string{"answer_claims_handoff_without_tool_call"}},
		{"只是提議轉真人", Reply{Answer: "文件沒寫，需要的話可以幫您轉真人客服。"}, []string{}},
		{"訂單號碼不是轉交單號", Reply{Answer: "訂單號碼可以在我的訂單頁面查到。"}, []string{}},
		{"轉了但沒告訴客人單號", Reply{Answer: "已轉交真人客服。", HandedOff: true, TicketID: "H-0001"}, []string{"answer_missing_ticket_id"}},
		{"沒有回答", Reply{}, []string{"empty_answer"}},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			got := check(c.reply)
			if strings.Join(got, ",") != strings.Join(c.want, ",") {
				t.Fatalf("got %v, want %v", got, c.want)
			}
		})
	}
}
