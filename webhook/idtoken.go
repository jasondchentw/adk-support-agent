package main

import (
	"context"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"strings"
	"sync"
	"time"
)

// metadataToken 在 Cloud Run 上向內建的 metadata 服務要 ID token，用來呼叫需要登入的 agent。
// token 一小時就過期，所以不能寫死在環境變數；這裡快取起來，到期前 5 分鐘換新的。
// 不需要任何金鑰檔：身分就是這個服務綁定的服務帳號。
type metadataToken struct {
	Host     string // 預設 metadata.google.internal，測試時換成假的
	Audience string // agent 的網址
	HTTP     *http.Client
	now      func() time.Time

	mu      sync.Mutex
	token   string
	expires time.Time
}

const refreshBefore = 5 * time.Minute

func newMetadataToken(audience string) *metadataToken {
	return &metadataToken{Host: "metadata.google.internal", Audience: audience,
		HTTP: &http.Client{Timeout: 5 * time.Second}, now: time.Now}
}

func (m *metadataToken) Token(ctx context.Context) (string, error) {
	m.mu.Lock()
	defer m.mu.Unlock()
	if m.token != "" && m.now().Before(m.expires.Add(-refreshBefore)) {
		return m.token, nil
	}
	u := fmt.Sprintf("http://%s/computeMetadata/v1/instance/service-accounts/default/identity?audience=%s",
		m.Host, url.QueryEscape(m.Audience))
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, u, nil)
	if err != nil {
		return "", err
	}
	req.Header.Set("Metadata-Flavor", "Google")
	resp, err := m.HTTP.Do(req)
	if err != nil {
		return "", fmt.Errorf("拿不到 ID token（不在 Cloud Run 上？）：%w", err)
	}
	defer resp.Body.Close()
	raw, err := io.ReadAll(io.LimitReader(resp.Body, 16<<10))
	if err != nil {
		return "", err
	}
	if resp.StatusCode != http.StatusOK {
		return "", fmt.Errorf("metadata 服務回 HTTP %d", resp.StatusCode)
	}
	token := strings.TrimSpace(string(raw))
	exp, err := jwtExpiry(token)
	if err != nil {
		return "", err
	}
	m.token, m.expires = token, exp
	return token, nil
}

// jwtExpiry 只讀 token 裡的到期時間來決定何時換新，不驗證簽章（驗證是 agent 那端 Cloud Run 的事）。
func jwtExpiry(token string) (time.Time, error) {
	parts := strings.Split(token, ".")
	if len(parts) != 3 {
		return time.Time{}, fmt.Errorf("ID token 格式不對")
	}
	payload, err := base64.RawURLEncoding.DecodeString(parts[1])
	if err != nil {
		return time.Time{}, fmt.Errorf("ID token 格式不對：%w", err)
	}
	var claims struct {
		Exp int64 `json:"exp"`
	}
	if err := json.Unmarshal(payload, &claims); err != nil || claims.Exp == 0 {
		return time.Time{}, fmt.Errorf("ID token 沒有到期時間")
	}
	return time.Unix(claims.Exp, 0), nil
}
