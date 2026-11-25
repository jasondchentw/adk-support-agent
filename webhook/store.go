package main

import (
	"sync"
	"time"
)

// dedupe 記住處理過的 event_id。CRM 沒收到回應時常會重送同一個事件，
// 重送時直接回上次的結果，不再問一次 agent，避免開出兩張轉交單。
// 同一個事件同時進來兩次時，第二個會等第一個做完再拿同一份結果。
type dedupe struct {
	mu      sync.Mutex
	ttl     time.Duration
	entries map[string]*dedupeEntry
	now     func() time.Time
}

type dedupeEntry struct {
	hash    [32]byte // 請求內容的雜湊，同一個 event_id 換了內容要擋下來
	done    chan struct{}
	result  []byte
	status  int
	expires time.Time
}

func newDedupe(ttl time.Duration) *dedupe {
	return &dedupe{ttl: ttl, entries: map[string]*dedupeEntry{}, now: time.Now}
}

// begin 回傳 (entry, true) 代表呼叫者是第一個，要負責處理並呼叫 finish 或 abort；
// 回傳 (entry, false) 代表已經有人處理過或正在處理，等 entry.done 關閉後讀結果。
func (d *dedupe) begin(id string, hash [32]byte) (*dedupeEntry, bool) {
	d.mu.Lock()
	defer d.mu.Unlock()
	now := d.now()
	for key, e := range d.entries { // 順手清掉過期的，量不大，不另外開排程
		if !e.expires.IsZero() && now.After(e.expires) {
			delete(d.entries, key)
		}
	}
	if e, ok := d.entries[id]; ok {
		return e, false
	}
	e := &dedupeEntry{hash: hash, done: make(chan struct{})}
	d.entries[id] = e
	return e, true
}

// finish 記住結果（成功，或結果不明的失敗），期限內的重送都拿這一份，不再問 agent。
func (d *dedupe) finish(id string, e *dedupeEntry, status int, result []byte) {
	d.mu.Lock()
	e.status, e.result, e.expires = status, result, d.now().Add(d.ttl)
	d.mu.Unlock()
	close(e.done)
}

// abort：確定沒送進 agent 的失敗不記住，讓 CRM 之後重送還能再試。等待中的請求會拿到 status 0，自己回錯誤。
func (d *dedupe) abort(id string, e *dedupeEntry) {
	d.mu.Lock()
	delete(d.entries, id)
	d.mu.Unlock()
	close(e.done)
}
