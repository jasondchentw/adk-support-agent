"""對已經跑起來的 agent 服務（本機容器或 Cloud Run）問兩題，確認整條路是通的。只用標準函式庫。

用法：
  python deploy/smoke_test.py --url http://localhost:8080
  python deploy/smoke_test.py --url https://<服務網址> --token "$(gcloud auth print-identity-token)"

兩題都只檢查行為，不比對字句，所以規則版、本機模型、Gemini 都能用：
  1. 知識庫有答案的題目：要先呼叫 search_kb，回答裡要有文件裡的數字。
  2. 知識庫沒有答案的題目：要呼叫 handoff_to_human，回答裡的單號要是工具回傳的那一個。
全部通過回傳 0，否則回傳 1。
"""
import argparse
import json
import sys
import urllib.request

APP, USER = "support_agent", "smoke-test"
CHECKS = [
    {"name": "有答案的題目", "question": "API 每分鐘請求次數上限", "must_call": "search_kb", "must_say": "60"},
    {"name": "要轉真人的題目", "question": "你們有賣禮物卡嗎", "must_call": "handoff_to_human", "must_say": None},
]


def request(url, token, path, body=None, method="GET"):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url.rstrip("/") + path, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=300) as response:
        return json.load(response)


def summarize(events):
    """把 /run 回傳的事件整理成：呼叫了哪些工具、轉交工具回了哪些單號、客人看到的回答。"""
    calls, tickets, answer = [], [], ""
    for event in events:
        for part in (event.get("content") or {}).get("parts") or []:
            if part.get("functionCall"):
                calls.append(part["functionCall"]["name"])
            if part.get("functionResponse"):
                ticket = (part["functionResponse"].get("response") or {}).get("ticket_id")
                if ticket:
                    tickets.append(ticket)
            if part.get("text") and not part.get("thought"):
                answer = part["text"]          # 最後一段給客人看的文字
    return calls, tickets, answer.strip()


def judge(check, calls, tickets, answer):
    problems = []
    if check["must_call"] not in calls:
        problems.append(f"沒有呼叫 {check['must_call']}（實際：{calls or '沒有呼叫工具'}）")
    if check["must_say"] and check["must_say"] not in answer:
        problems.append(f"回答裡沒有「{check['must_say']}」")
    if check["must_call"] == "handoff_to_human" and tickets and tickets[-1] not in answer:
        problems.append(f"回答沒有告知工具回傳的單號 {tickets[-1]}")
    if not answer:
        problems.append("沒有回答")
    return problems


def main():
    parser = argparse.ArgumentParser(description="對 agent 服務做冒煙測試")
    parser.add_argument("--url", default="http://localhost:8080")
    parser.add_argument("--token", default=None, help="Cloud Run 要求登入時，放 gcloud auth print-identity-token 的結果")
    args = parser.parse_args()

    apps = request(args.url, args.token, "/list-apps")
    if APP not in apps:
        print(f"不通過：服務上沒有 {APP}（有的是 {apps}）")
        return 1
    failed = 0
    for check in CHECKS:
        session = request(args.url, args.token, f"/apps/{APP}/users/{USER}/sessions", {}, "POST")
        events = request(args.url, args.token, "/run", {
            "appName": APP, "userId": USER, "sessionId": session["id"],
            "newMessage": {"role": "user", "parts": [{"text": check["question"]}]},
        }, "POST")
        calls, tickets, answer = summarize(events)
        problems = judge(check, calls, tickets, answer)
        failed += bool(problems)
        print(f"{'不通過' if problems else '通過'}｜{check['name']}：{check['question']}")
        print(f"    工具：{' → '.join(calls) or '無'}")
        print(f"    回答：{answer[:100]}")
        for problem in problems:
            print(f"    問題：{problem}")
    print(f"\n{len(CHECKS) - failed}/{len(CHECKS)} 通過")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
