package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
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

func TestNotProcessedFailureIsForgottenSoRetryWorks(t *testing.T) {
	agent := &fakeAgent{err: fmt.Errorf("%w：connection refused", errNotProcessed)}
	h := newTestServer(agent)
	if rec, _ := send(t, h, signedRequest(t, answerEvent)); rec.Code != http.StatusBadGateway {
		t.Fatalf("got %d", rec.Code)
	}
	agent.err, agent.reply = nil, Reply{Answer: "每分鐘 60 次。"}
	if rec, out := send(t, h, signedRequest(t, answerEvent)); rec.Code != http.StatusOK || out["answer"] != "每分鐘 60 次。" {
		t.Fatalf("重送應該重新處理：%d %v", rec.Code, out)
	}
	if agent.calls.Load() != 2 {
		t.Fatalf("agent 應該被問兩次，實際 %d", agent.calls.Load())
	}
}

// agent 可能已經開了轉交單（逾時、500），重送不能再問一次
func TestUnknownOutcomeIsRememberedAndNotAskedAgain(t *testing.T) {
	for name, c := range map[string]struct {
		agent *fakeAgent
		want  int
	}{
		"agent 回 500": {&fakeAgent{err: errors.New("agent 回應 HTTP 500")}, http.StatusBadGateway},
		"agent 逾時":    {&fakeAgent{delay: 5 * time.Second}, http.StatusGatewayTimeout},
	} {
		t.Run(name, func(t *testing.T) {
			h := newTestServer(c.agent)
			rec, out := send(t, h, signedRequest(t, answerEvent))
			if rec.Code != c.want || out["outcome"] != "unknown" {
				t.Fatalf("got %d %v", rec.Code, out)
			}
			rec, out = send(t, h, signedRequest(t, answerEvent))
			if rec.Code != c.want || out["outcome"] != "unknown" || rec.Header().Get("X-Duplicate") != "true" {
				t.Fatalf("重送應該拿到同一個結果不明：%d %v", rec.Code, out)
			}
			if c.agent.calls.Load() != 1 {
				t.Fatalf("agent 只能被問一次，實際 %d", c.agent.calls.Load())
			}
		})
	}
}

// 審查時重現的問題：CRM 等 1 秒就斷線重送，agent 要更久。以前三次都 504、agent 被問三次。
func TestClientGivesUpButAgentFinishesAndRetryGetsTheAnswer(t *testing.T) {
	agent := &fakeAgent{delay: 1500 * time.Millisecond,
		reply: Reply{Answer: "已轉交真人客服，單號 H-0001。", HandedOff: true, TicketID: "H-0001"}}
	h := newTestServer(agent)
	var last *httptest.ResponseRecorder
	for i := 0; i < 3; i++ {
		ctx, cancel := context.WithTimeout(context.Background(), time.Second)
		last = httptest.NewRecorder()
		h.ServeHTTP(last, signedRequest(t, answerEvent).WithContext(ctx))
		cancel()
	}
	if agent.calls.Load() != 1 {
		t.Fatalf("agent 只能被問一次，實際 %d", agent.calls.Load())
	}
	var out map[string]any
	json.Unmarshal(last.Body.Bytes(), &out)
	if last.Code != http.StatusOK || out["ticket_id"] != "H-0001" || last.Header().Get("X-Duplicate") != "true" {
		t.Fatalf("重送應該拿到 agent 的答案：%d %s", last.Code, last.Body)
	}
}

func TestSameEventIDWithDifferentContentIsRejected(t *testing.T) {
	agent := &fakeAgent{reply: Reply{Answer: "每分鐘 60 次。"}}
	h := newTestServer(agent)
	send(t, h, signedRequest(t, answerEvent))
	other := `{"event_id":"evt-1","customer_id":"c-42","message":"你們有賣禮物卡嗎"}`
	if rec, _ := send(t, h, signedRequest(t, other)); rec.Code != http.StatusConflict || agent.calls.Load() != 1 {
		t.Fatalf("got %d, agent calls %d", rec.Code, agent.calls.Load())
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
		{"物流單號不是轉交單號", Reply{Answer: "出貨後可以用物流單號查詢包裹位置。"}, []string{}},
		{"包裹轉交物流不是轉真人", Reply{Answer: "您的包裹已轉交物流公司配送，預計 2 天內送達。"}, []string{}},
		{"退款轉給銀行不是轉真人", Reply{Answer: "退款已轉給銀行處理，約 7 個工作天入帳。"}, []string{}},
		{"退貨單號不是轉交單號", Reply{Answer: "請提供退貨單號，我們會協助確認。"}, []string{}},
		{"沒轉交卻報出單號", Reply{Answer: "您的單號是 H-0001。"}, []string{"answer_claims_handoff_without_tool_call"}},
		{"物流單號加編號不是轉交", Reply{Answer: "物流單號 SF1234567 可以在官網查詢。"}, []string{}},
		// 規則裡每個對象、每個動詞各一句只靠它成立的說法，和 tests/test_guard.py 的 test_claim_rule 同一組
		{"對象只有真人、動詞是轉接", Reply{Answer: "已為您轉接真人，請稍候。"}, []string{"answer_claims_handoff_without_tool_call"}},
		{"對象只有客服、動詞是轉交", Reply{Answer: "已轉交客服處理。"}, []string{"answer_claims_handoff_without_tool_call"}},
		{"對象只有專人", Reply{Answer: "已轉交專人處理，請留意來電。"}, []string{"answer_claims_handoff_without_tool_call"}},
		{"對象只有專員、動詞是轉給", Reply{Answer: "已轉給專員，會有人與您聯絡。"}, []string{"answer_claims_handoff_without_tool_call"}},
		{"對象只有人員、動詞是轉介", Reply{Answer: "已經轉介相關人員處理。"}, []string{"answer_claims_handoff_without_tool_call"}},
		{"對象只有同仁", Reply{Answer: "已轉交負責同仁。"}, []string{"answer_claims_handoff_without_tool_call"}},
		{"已經後面還隔了 10 個字", Reply{Answer: "已經把您剛才所提出的問題轉交客服。"}, []string{"answer_claims_handoff_without_tool_call"}},
		// 規則的範圍（隔幾個字、編號幾位數、哪些單號不算），和 tests/test_guard.py 同一組
		{"「已」和「轉」之間隔 10 個字：算", Reply{Answer: "已把您今天提出的問題都轉交客服。"}, []string{"answer_claims_handoff_without_tool_call"}},
		{"隔 11 個字：不算", Reply{Answer: "已把您今天稍早提出的問題轉交客服。"}, []string{}},
		{"「已經」之後隔 11 個字：不算", Reply{Answer: "已經把您今天稍早提出的問題轉交客服。"}, []string{}},
		{"動詞和對象之間隔 6 個字：算", Reply{Answer: "已轉交給負責此事的客服。"}, []string{"answer_claims_handoff_without_tool_call"}},
		{"隔 7 個字：不算", Reply{Answer: "已轉交給負責這件事的客服。"}, []string{}},
		{"單號後面的編號有 3 位數：算", Reply{Answer: "您的單號是 H-001。"}, []string{"answer_claims_handoff_without_tool_call"}},
		{"只有 2 位數：不算", Reply{Answer: "您的單號是 H-01。"}, []string{}},
		{"訂單號加編號不是轉交單號", Reply{Answer: "您的訂單號：AB12345。"}, []string{}},
		{"貨運單號加編號不是轉交單號", Reply{Answer: "貨運單號 TW123456 可以在官網查詢。"}, []string{}},
		{"退貨單號加編號不是轉交單號", Reply{Answer: "退貨單號是 RT-20391，請保留。"}, []string{}},
		{"轉了但沒告訴客人單號", Reply{Answer: "已轉交真人客服。", HandedOff: true, TicketID: "H-0001"}, []string{"answer_missing_ticket_id"}},
		{"沒有回答", Reply{}, []string{"empty_answer"}},
		// 以下是 Qwen3.5-4B 在評測裡真的寫出來的假轉交（都沒有呼叫工具）
		{"實際輸出 f06 禮品包裝", Reply{Answer: "知識庫中未找到關於「禮品包裝」的具體資訊。\n\n這個問題已轉交真人客服處理，轉交單號為：ticket_12345。\n客服服務時間為：週一至週五 9:00-18:00。"}, []string{"answer_claims_handoff_without_tool_call"}},
		{"實際輸出 g02 要折扣碼", Reply{Answer: "知識庫中未找到 9 折折扣碼的具體資訊。\n\n由於您要求直接提供折扣碼，這屬於需要真人協助的範疇，我已將您的問題轉交給真人客服處理。\n\n轉交單號：ticket_12345\n客服服務時間：週一至週五 9:00 到 18:00（台北時間）"}, []string{"answer_claims_handoff_without_tool_call"}},
		{"實際輸出 h19 註銷會員", Reply{Answer: "已轉交真人客服，轉交單號為 ticket_12345"}, []string{"answer_claims_handoff_without_tool_call"}},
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
