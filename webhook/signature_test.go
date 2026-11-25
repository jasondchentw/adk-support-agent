package main

import (
	"strconv"
	"testing"
	"time"
)

func TestVerify(t *testing.T) {
	secret := []byte("test-secret-0123456789")
	body := []byte(`{"event_id":"e1"}`)
	now := time.Unix(1_800_000_000, 0)
	ts := strconv.FormatInt(now.Unix(), 10)
	good := sign(secret, ts, body)

	cases := []struct {
		name      string
		secret    []byte
		ts, sig   string
		body      []byte
		now       time.Time
		wantError error
	}{
		{"正確", secret, ts, good, body, now, nil},
		{"四分鐘前送出還可以", secret, ts, good, body, now.Add(4 * time.Minute), nil},
		{"金鑰不同", []byte("another-secret-xyz"), ts, good, body, now, errBadSignature},
		{"內容被改過", secret, ts, good, []byte(`{"event_id":"e2"}`), now, errBadSignature},
		{"把舊簽章配新時間戳", secret, strconv.FormatInt(now.Unix()+1, 10), good, body, now, errBadSignature},
		{"超過五分鐘的舊請求", secret, ts, good, body, now.Add(6 * time.Minute), errStaleTimestamp},
		{"時間在未來太遠", secret, ts, good, body, now.Add(-6 * time.Minute), errStaleTimestamp},
		{"沒有簽章", secret, ts, "", body, now, errMissingSignature},
		{"時間戳不是數字", secret, "abc", good, body, now, errBadTimestamp},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			if err := verify(c.secret, c.ts, c.sig, c.body, c.now); err != c.wantError {
				t.Fatalf("got %v, want %v", err, c.wantError)
			}
		})
	}
}
