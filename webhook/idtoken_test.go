package main

import (
	"context"
	"encoding/base64"
	"errors"
	"fmt"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync/atomic"
	"testing"
	"time"
)

func fakeJWT(exp time.Time) string {
	enc := base64.RawURLEncoding.EncodeToString
	return enc([]byte(`{"alg":"RS256"}`)) + "." + enc([]byte(fmt.Sprintf(`{"exp":%d}`, exp.Unix()))) + ".sig"
}

func TestMetadataTokenIsCachedAndRefreshedBeforeExpiry(t *testing.T) {
	now := time.Unix(1_800_000_000, 0)
	var calls atomic.Int32
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		calls.Add(1)
		if r.Header.Get("Metadata-Flavor") != "Google" || r.URL.Query().Get("audience") != "https://agent.example" {
			http.Error(w, "bad request", http.StatusBadRequest)
			return
		}
		w.Write([]byte(fakeJWT(now.Add(time.Hour))))
	}))
	defer srv.Close()
	m := newMetadataToken("https://agent.example")
	m.Host = strings.TrimPrefix(srv.URL, "http://")
	m.now = func() time.Time { return now }

	for i := 0; i < 3; i++ {
		if _, err := m.Token(context.Background()); err != nil {
			t.Fatal(err)
		}
	}
	if calls.Load() != 1 {
		t.Fatalf("一小時內應該只拿一次，實際 %d", calls.Load())
	}
	now = now.Add(56 * time.Minute) // 到期前 4 分鐘：要換新
	if _, err := m.Token(context.Background()); err != nil || calls.Load() != 2 {
		t.Fatalf("快到期應該換新：err %v, calls %d", err, calls.Load())
	}
}

func TestMetadataTokenErrors(t *testing.T) {
	for name, body := range map[string]string{"不是 JWT": "garbage", "沒有到期時間": "a." + base64.RawURLEncoding.EncodeToString([]byte(`{}`)) + ".c"} {
		t.Run(name, func(t *testing.T) {
			srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { w.Write([]byte(body)) }))
			defer srv.Close()
			m := newMetadataToken("https://agent.example")
			m.Host = strings.TrimPrefix(srv.URL, "http://")
			if _, err := m.Token(context.Background()); err == nil {
				t.Fatal("應該失敗")
			}
		})
	}
}

func TestAgentClientUsesTokenSourceAndTreatsTokenFailureAsNotSent(t *testing.T) {
	adk := &fakeADK{}
	srv := httptest.NewServer(adk)
	defer srv.Close()
	c := newTestClient(srv.URL)
	c.TokenSource = func(context.Context) (string, error) { return "fresh-token", nil }
	if _, err := c.Ask(context.Background(), "c", "hi"); err != nil || adk.authHeader.Load() != "Bearer fresh-token" {
		t.Fatalf("err %v, auth %v", err, adk.authHeader.Load())
	}
	// session 已經開好，之後 metadata 服務掛了：請求沒送出，要能讓 CRM 重送，不能算結果不明
	runsBefore := adk.runs.Load()
	c.TokenSource = func(context.Context) (string, error) { return "", fmt.Errorf("metadata down") }
	if _, err := c.Ask(context.Background(), "c", "hi"); !errors.Is(err, errNotProcessed) || adk.runs.Load() != runsBefore {
		t.Fatalf("err %v, runs %d→%d", err, runsBefore, adk.runs.Load())
	}
}
