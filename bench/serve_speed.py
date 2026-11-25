"""量 OpenAI 相容服務（例如 vLLM）一次只處理一個請求時的速度。只用標準函式庫，任何 Python 3 都能跑。

用法：
  python bench/serve_speed.py --model <服務上的模型名稱>
  python bench/serve_speed.py --model <名稱> --thinking on      # 逐次請求打開思考（Qwen3 系列）
  python bench/serve_speed.py --model <名稱> --base http://localhost:8000/v1 --max-tokens 200
  python bench/serve_speed.py --model <名稱> --concurrency 1,4,8   # 同時送多個請求，量總吞吐量

輸出每個問題的耗時、輸出 token 數和速度，最後是整體速度。第一個請求只用來暖機，不計入。
速度 = 輸出 token ÷ 整個請求的時間，所以包含讀輸入的時間；輸入很短，影響不大。
"""
import argparse
import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

PROMPTS = [
    "用三句話說明什麼是保固。",
    "寫一段大約一百字的文字，介紹網路商店的退貨流程。",
    "列出五個客服人員常被問到的問題。",
    "解釋「貨到付款」和「線上刷卡」的差別。",
    "用條列方式說明忘記密碼時該怎麼做。",
]


def ask(base, model, prompt, max_tokens, thinking):
    body = {"model": model, "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens, "temperature": 0}
    if thinking in ("on", "off"):
        body["chat_template_kwargs"] = {"enable_thinking": thinking == "on"}
    request = urllib.request.Request(base.rstrip("/") + "/chat/completions", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
    start = time.perf_counter()
    with urllib.request.urlopen(request, timeout=600) as response:
        data = json.load(response)
    return time.perf_counter() - start, data["usage"]["completion_tokens"]


def concurrency_table(base, model, levels, max_tokens, thinking, rounds):
    """每個等級同時送 n 個請求、等全部回來算一輪，跑 rounds 輪。
    總吞吐量 = 所有輸出 token ÷ 實際經過的時間；平均每個請求的速度 = 各請求自己的 token ÷ 自己的耗時，再取平均。"""
    print("| 同時請求數 | 請求總數 | 輸出 token | 花費（秒） | 總吞吐量 token/秒 | 平均每個請求 token/秒 |")
    print("|---|---|---|---|---|---|")
    for n in levels:
        wall = tokens = 0
        per_request = []
        for r in range(rounds):
            prompts = [PROMPTS[(r * n + i) % len(PROMPTS)] for i in range(n)]
            start = time.perf_counter()
            with ThreadPoolExecutor(max_workers=n) as pool:
                results = list(pool.map(lambda p: ask(base, model, p, max_tokens, thinking), prompts))
            wall += time.perf_counter() - start
            tokens += sum(t for _, t in results)
            per_request += [t / s for s, t in results]
        print(f"| {n} | {n * rounds} | {tokens} | {wall:.1f} | {tokens / wall:.1f} | "
              f"{sum(per_request) / len(per_request):.1f} |", flush=True)


def main():
    parser = argparse.ArgumentParser(description="量單一請求的輸出速度")
    parser.add_argument("--model", required=True)
    parser.add_argument("--base", default="http://localhost:8000/v1")
    parser.add_argument("--max-tokens", type=int, default=200)
    parser.add_argument("--thinking", choices=["on", "off"], default=None)
    parser.add_argument("--concurrency", default=None,
                        help="逗號分隔的同時請求數，例如 1,4,8。有給就改量總吞吐量")
    parser.add_argument("--rounds", type=int, default=2, help="並發測試每個等級跑幾輪")
    args = parser.parse_args()

    ask(args.base, args.model, "你好", 8, args.thinking)             # 暖機
    if args.concurrency:
        levels = [int(x) for x in args.concurrency.split(",") if x.strip()]
        concurrency_table(args.base, args.model, levels, args.max_tokens, args.thinking, args.rounds)
        print(f"\n模型：{args.model}　思考：{args.thinking or '服務預設'}　每個請求最多 {args.max_tokens} token")
        return
    total_seconds = total_tokens = 0
    print("| 問題 | 耗時（秒） | 輸出 token | token/秒 |")
    print("|---|---|---|---|")
    for prompt in PROMPTS:
        seconds, tokens = ask(args.base, args.model, prompt, args.max_tokens, args.thinking)
        total_seconds += seconds
        total_tokens += tokens
        print(f"| {prompt[:14]}… | {seconds:.1f} | {tokens} | {tokens / seconds:.1f} |")
    print(f"\n模型：{args.model}　思考：{args.thinking or '服務預設'}")
    print(f"整體：{total_tokens} token ÷ {total_seconds:.1f} 秒 = {total_tokens / total_seconds:.1f} token/秒")


if __name__ == "__main__":
    main()
