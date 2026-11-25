"""端對端檢查：簽好名的工單送進 webhook，確認轉到 agent 再回來。

用法：WEBHOOK_SECRET=... python3 deploy/webhook_smoke.py --url http://localhost:8081
只用標準函式庫。agent 用規則版就能跑。
"""
import argparse
import hashlib
import hmac
import json
import os
import sys
import time
import urllib.error
import urllib.request


def post(url, secret, payload, *, signature=None):
    body = json.dumps(payload, ensure_ascii=False).encode()
    ts = str(int(time.time()))
    sig = signature or "sha256=" + hmac.new(secret.encode(), f"{ts}.".encode() + body, hashlib.sha256).hexdigest()
    req = urllib.request.Request(url + "/webhook/ticket", data=body, method="POST",
                                 headers={"Content-Type": "application/json", "X-Timestamp": ts, "X-Signature": sig})
    try:
        with urllib.request.urlopen(req, timeout=150) as r:
            return r.status, dict(r.headers), json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://localhost:8081")
    args = p.parse_args()
    secret = os.environ["WEBHOOK_SECRET"]
    run = str(int(time.time()))
    failures = []

    def expect(name, ok, detail):
        print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  → {detail}"))
        if not ok:
            failures.append(name)

    status, _, out = post(args.url, secret, {"event_id": f"kb-{run}", "customer_id": "c-1", "message": "API 每分鐘請求次數上限"})
    expect("文件有答案：照文件回答", status == 200 and "search_kb" in out["tools"] and "60" in out["answer"]
           and not out["handed_off"] and out["warnings"] == [], (status, out))

    gift = {"event_id": f"gift-{run}", "customer_id": "c-2", "message": "你們有賣禮物卡嗎"}
    status, _, out = post(args.url, secret, gift)
    expect("文件沒有：轉真人並告訴客人單號", status == 200 and out["handed_off"] and out.get("ticket_id")
           and out["ticket_id"] in out["answer"] and out["warnings"] == [], (status, out))

    status, headers, again = post(args.url, secret, gift)
    expect("同一個事件重送：回同一份結果、不重複開單", status == 200 and headers.get("X-Duplicate") == "true"
           and again == out, (status, again))

    status, _, _ = post(args.url, secret, {"event_id": f"bad-{run}", "customer_id": "c-3", "message": "hi"},
                        signature="sha256=" + "0" * 64)
    expect("簽章不對：拒絕", status == 401, status)

    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
