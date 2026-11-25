package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"
)

// fakeADK 模擬 ADK api_server 的兩個端點。
type fakeADK struct {
	sessionsCreated atomic.Int32
	sessionDelay    time.Duration
	sessionStatus   int // 不是 0 就讓開 session 一直失敗
	runs            atomic.Int32
	runStatus       []int // 依序回的 HTTP 狀態，用完之後都回 200
	lostSessions    map[string]bool
	authHeader      atomic.Value
}

func (f *fakeADK) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	if auth := r.Header.Get("Authorization"); auth != "" {
		f.authHeader.Store(auth)
	}
	switch {
	case strings.HasSuffix(r.URL.Path, "/sessions"):
		time.Sleep(f.sessionDelay)
		if f.sessionStatus != 0 {
			http.Error(w, "boom", f.sessionStatus)
			return
		}
		n := f.sessionsCreated.Add(1)
		json.NewEncoder(w).Encode(map[string]string{"id": fmt.Sprintf("s%d", n)})
	case r.URL.Path == "/run":
		i := int(f.runs.Add(1)) - 1
		var body struct {
			SessionID string `json:"sessionId"`
		}
		json.NewDecoder(r.Body).Decode(&body)
		if f.lostSessions[body.SessionID] {
			http.Error(w, `{"detail":"Session not found"}`, http.StatusNotFound)
			return
		}
		if i < len(f.runStatus) && f.runStatus[i] != http.StatusOK {
			http.Error(w, "boom", f.runStatus[i])
			return
		}
		w.Write([]byte(`[
		  {"content":{"parts":[{"functionCall":{"name":"search_kb","args":{}}}]}},
		  {"content":{"parts":[{"functionResponse":{"name":"search_kb","response":{"found":false}}}]}},
		  {"content":{"parts":[{"functionCall":{"name":"handoff_to_human","args":{}}}]}},
		  {"content":{"parts":[{"functionResponse":{"name":"handoff_to_human","response":{"ticket_id":"H-0001"}}}]}},
		  {"content":{"parts":[{"text":"先想一下要不要轉。","thought":true},{"text":"已轉交真人客服，單號 H-0001。"}]}}
		]`))
	default:
		http.NotFound(w, r)
	}
}

func newTestClient(url string) *AgentClient {
	c := NewAgentClient(url, "support_agent", "", 2*time.Second)
	c.Backoff = time.Millisecond
	return c
}

func TestAskParsesToolsTicketAndSkipsThinking(t *testing.T) {
	adk := &fakeADK{}
	srv := httptest.NewServer(adk)
	defer srv.Close()
	reply, err := newTestClient(srv.URL).Ask(context.Background(), "c-1", "禮物卡")
	if err != nil {
		t.Fatal(err)
	}
	if reply.Answer != "已轉交真人客服，單號 H-0001。" || !reply.HandedOff || reply.TicketID != "H-0001" ||
		strings.Join(reply.Tools, ",") != "search_kb,handoff_to_human" {
		t.Fatalf("got %+v", reply)
	}
}

func TestSessionIsReusedPerCustomerAndTokenIsSent(t *testing.T) {
	adk := &fakeADK{}
	srv := httptest.NewServer(adk)
	defer srv.Close()
	c := newTestClient(srv.URL)
	c.Token = "id-token"
	for _, customer := range []string{"a", "a", "b"} {
		if _, err := c.Ask(context.Background(), customer, "hi"); err != nil {
			t.Fatal(err)
		}
	}
	if adk.sessionsCreated.Load() != 2 {
		t.Fatalf("兩個客人應該各開一個 session，實際 %d", adk.sessionsCreated.Load())
	}
	if adk.authHeader.Load() != "Bearer id-token" {
		t.Fatalf("沒帶 token：%v", adk.authHeader.Load())
	}
}

func TestLostSessionIsRecreated(t *testing.T) {
	adk := &fakeADK{lostSessions: map[string]bool{"s1": true}} // agent 重啟，s1 不見了
	srv := httptest.NewServer(adk)
	defer srv.Close()
	reply, err := newTestClient(srv.URL).Ask(context.Background(), "c-1", "hi")
	if err != nil || reply.TicketID != "H-0001" || adk.sessionsCreated.Load() != 2 {
		t.Fatalf("err %v, reply %+v, sessions %d", err, reply, adk.sessionsCreated.Load())
	}
}

func TestRunRetriesOnlyWhenTheRequestSurelyWasNotProcessed(t *testing.T) {
	cases := []struct {
		name           string
		adk            *fakeADK
		wantRuns       int32
		wantErr        bool
		wantResendable bool
	}{
		{"503 會重送", &fakeADK{runStatus: []int{503, 503}}, 3, false, false},
		{"429 一直來：放棄，可以讓 CRM 重送", &fakeADK{runStatus: []int{429, 429, 429}}, 3, true, true},
		{"500 不重送（agent 可能已經轉交了）", &fakeADK{runStatus: []int{500}}, 1, true, false},
		{"502 不重送（代理後面可能處理到一半）", &fakeADK{runStatus: []int{502}}, 1, true, false},
		{"開不了 session：沒送進 agent", &fakeADK{sessionStatus: 500}, 0, true, true},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			srv := httptest.NewServer(c.adk)
			defer srv.Close()
			_, err := newTestClient(srv.URL).Ask(context.Background(), "c", "hi")
			if (err != nil) != c.wantErr || c.adk.runs.Load() != c.wantRuns || errors.Is(err, errNotProcessed) != c.wantResendable {
				t.Fatalf("err %v, runs %d, resendable %v", err, c.adk.runs.Load(), errors.Is(err, errNotProcessed))
			}
		})
	}
	t.Run("連不上：重試後放棄，可以讓 CRM 重送", func(t *testing.T) {
		srv := httptest.NewServer(&fakeADK{})
		url := srv.URL
		srv.Close()
		if _, err := newTestClient(url).Ask(context.Background(), "c", "hi"); !errors.Is(err, errNotProcessed) {
			t.Fatalf("got %v", err)
		}
	})
}

func TestSameCustomerConcurrentMessagesShareOneSession(t *testing.T) {
	adk := &fakeADK{sessionDelay: 100 * time.Millisecond}
	srv := httptest.NewServer(adk)
	defer srv.Close()
	c := newTestClient(srv.URL)
	var wg sync.WaitGroup
	for i := 0; i < 5; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			if _, err := c.Ask(context.Background(), "same", "hi"); err != nil {
				t.Error(err)
			}
		}()
	}
	wg.Wait()
	if adk.sessionsCreated.Load() != 1 {
		t.Fatalf("同一個客人應該只有一個 session，實際 %d", adk.sessionsCreated.Load())
	}
}
