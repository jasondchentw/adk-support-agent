package main

import (
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"strconv"
	"strings"
	"time"
)

// 簽章規則（和 Stripe 的做法類似）：
//
//	X-Timestamp: Unix 秒數
//	X-Signature: sha256=<hex(HMAC-SHA256(secret, timestamp + "." + body))>
//
// 把時間戳記算進簽章裡，舊的請求被攔下來重送時，時間差會超過容許範圍而被拒絕。
const maxClockSkew = 5 * time.Minute

var (
	errMissingSignature = errors.New("缺少 X-Signature 或 X-Timestamp")
	errBadTimestamp     = errors.New("X-Timestamp 格式不對")
	errStaleTimestamp   = errors.New("X-Timestamp 和伺服器時間相差超過 5 分鐘")
	errBadSignature     = errors.New("簽章不符")
)

func sign(secret []byte, timestamp string, body []byte) string {
	mac := hmac.New(sha256.New, secret)
	mac.Write([]byte(timestamp))
	mac.Write([]byte("."))
	mac.Write(body)
	return "sha256=" + hex.EncodeToString(mac.Sum(nil))
}

func verify(secret []byte, timestamp, signature string, body []byte, now time.Time) error {
	if timestamp == "" || signature == "" {
		return errMissingSignature
	}
	seconds, err := strconv.ParseInt(strings.TrimSpace(timestamp), 10, 64)
	if err != nil {
		return errBadTimestamp
	}
	if skew := now.Sub(time.Unix(seconds, 0)); skew > maxClockSkew || skew < -maxClockSkew {
		return errStaleTimestamp
	}
	// hmac.Equal 比較時間固定，不會因為前幾個字元對了就比較快，避免被逐字猜出簽章
	if !hmac.Equal([]byte(sign(secret, timestamp, body)), []byte(strings.TrimSpace(signature))) {
		return errBadSignature
	}
	return nil
}
