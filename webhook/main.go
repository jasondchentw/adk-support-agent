// webhook：接模擬 CRM 送來的客服單事件，驗簽章、去重後交給 ADK 客服 agent，把回答和是否轉真人回給 CRM。
//
// 環境變數：
//
//	WEBHOOK_SECRET  必填，和 CRM 共用的簽章金鑰，至少 16 個字元
//	AGENT_URL       agent 服務位址，預設 http://localhost:8080
//	AGENT_APP       agent 名稱，預設 support_agent
//	AGENT_AUTH      設成 google：在 Cloud Run 上自動向 metadata 服務拿 ID token 呼叫 agent（會自動換新）
//	AGENT_TOKEN     固定帶這個 token，只適合手動測試（ID token 一小時就過期）
//	AGENT_TIMEOUT   等 agent 回答的上限，預設 120s
//	PORT            這個服務的埠號，預設 8081
package main

import (
	"context"
	"errors"
	"log/slog"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"
)

func main() {
	log := slog.New(slog.NewJSONHandler(os.Stdout, nil))
	secret := os.Getenv("WEBHOOK_SECRET")
	if len(secret) < 16 {
		// 沒有金鑰就不啟動，不要變成誰都能打的服務
		log.Error("WEBHOOK_SECRET 沒設定或少於 16 個字元，不啟動")
		os.Exit(1)
	}
	timeout, err := time.ParseDuration(env("AGENT_TIMEOUT", "120s"))
	if err != nil {
		log.Error("AGENT_TIMEOUT 格式不對", "value", os.Getenv("AGENT_TIMEOUT"))
		os.Exit(1)
	}
	agent := NewAgentClient(env("AGENT_URL", "http://localhost:8080"), env("AGENT_APP", "support_agent"),
		os.Getenv("AGENT_TOKEN"), timeout)
	switch auth := os.Getenv("AGENT_AUTH"); auth {
	case "":
	case "google":
		agent.TokenSource = newMetadataToken(agent.BaseURL).Token
	default:
		log.Error("AGENT_AUTH 只能是 google 或不設", "value", auth)
		os.Exit(1)
	}
	server := &http.Server{
		Addr:              ":" + env("PORT", "8081"),
		Handler:           NewServer([]byte(secret), agent, log, timeout).Routes(),
		ReadHeaderTimeout: 10 * time.Second,
		WriteTimeout:      timeout + 10*time.Second,
	}

	// Cloud Run 關機前會送 SIGTERM，收到後不再接新請求，把處理中的做完
	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGINT, syscall.SIGTERM)
	defer stop()
	go func() {
		log.Info("webhook 啟動", "addr", server.Addr, "agent", agent.BaseURL, "agent_auth", os.Getenv("AGENT_AUTH"))
		if err := server.ListenAndServe(); err != nil && !errors.Is(err, http.ErrServerClosed) {
			log.Error("服務停止", "error", err.Error())
			os.Exit(1)
		}
	}()
	<-ctx.Done()
	shutdown, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	server.Shutdown(shutdown)
	log.Info("webhook 已關閉")
}

func env(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}
