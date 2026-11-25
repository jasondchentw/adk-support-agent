package main

import (
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync/atomic"
	"testing"
	"time"
)

// fakeADK 模擬 ADK api_server 的兩個端點。
type fakeADK struct {
	sessionsCreated atomic.Int32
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
	t.Run("503 會重送", func(t *testing.T) {
		adk := &fakeADK{runStatus: []int{503, 503}}
		srv := httptest.NewServer(adk)
		defer srv.Close()
		if _, err := newTestClient(srv.URL).Ask(context.Background(), "c", "hi"); err != nil || adk.runs.Load() != 3 {
			t.Fatalf("err %v, runs %d", err, adk.runs.Load())
		}
	})
	t.Run("500 不重送（agent 可能已經轉交了）", func(t *testing.T) {
		adk := &fakeADK{runStatus: []int{500}}
		srv := httptest.NewServer(adk)
		defer srv.Close()
		if _, err := newTestClient(srv.URL).Ask(context.Background(), "c", "hi"); err == nil || adk.runs.Load() != 1 {
			t.Fatalf("err %v, runs %d", err, adk.runs.Load())
		}
	})
	t.Run("連不上時重試後放棄", func(t *testing.T) {
		srv := httptest.NewServer(&fakeADK{})
		url := srv.URL
		srv.Close()
		if _, err := newTestClient(url).Ask(context.Background(), "c", "hi"); err == nil {
			t.Fatal("應該失敗")
		}
	})
}
