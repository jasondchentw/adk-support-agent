"""從最新一次 `adk eval` 的結果整理時間和 token 用量。

用法（在專案根目錄）：python -m evals.timing support_core [整批秒數]

注意：`adk eval` 會同時送出多題，所以「每題耗時」含排隊時間，不是單題獨占模型的速度。
單一請求的速度請用 bench/serve_speed.py 量。
"""
import sys

from .summarize import latest


def case_stats(case_result):
    seconds = model_seconds = 0.0
    prompt = output = thoughts = calls = 0
    for inv in case_result["eval_metric_result_per_invocation"]:
        actual = inv["actual_invocation"]
        seconds += actual.get("duration") or 0.0
        model_seconds += actual.get("model_duration") or 0.0
        for event in (actual.get("intermediate_data") or {}).get("invocation_events", []):
            usage = event.get("usage_metadata") or {}
            if usage.get("total_token_count"):
                calls += 1
                prompt += usage.get("prompt_token_count") or 0
                output += usage.get("candidates_token_count") or 0
                thoughts += usage.get("thoughts_token_count") or 0
    return {"seconds": seconds, "model_seconds": model_seconds, "calls": calls,
            "prompt": prompt, "output": output, "thoughts": thoughts}


def render(eval_set_id, rows, wall_seconds=None):
    total = {k: sum(r[k] for _, r in rows) for k in rows[0][1]}
    lines = [f"## {eval_set_id}：時間與 token", "",
             "| 題目 | 耗時（秒） | 模型呼叫次數 | 輸入 token | 輸出 token | 其中思考 token |",
             "|---|---|---|---|---|---|"]
    for name, r in rows:
        lines.append(f"| {name} | {r['seconds']:.1f} | {r['calls']} | {r['prompt']} | {r['output']} | {r['thoughts']} |")
    lines += ["", "| 整批 | 數值 |", "|---|---|", f"| 題數 | {len(rows)} |",
              f"| 每題平均耗時（含排隊） | {total['seconds'] / len(rows):.1f} 秒 |",
              f"| 模型呼叫次數 | {total['calls']} |",
              f"| 輸入 token | {total['prompt']} |",
              f"| 輸出 token（含思考） | {total['output']} |",
              f"| 其中思考 token | {total['thoughts']} |"]
    if wall_seconds:
        lines.append(f"| 整批實際花費 | {wall_seconds:.0f} 秒 |")
        lines.append(f"| 整批輸出速度 | {total['output'] / wall_seconds:.1f} token/秒 |")
    return "\n".join(lines)


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    _, result = latest(argv[0])
    wall = float(argv[1]) if len(argv) > 1 else None
    cases = sorted(result["eval_case_results"], key=lambda c: c["eval_id"])
    print(render(argv[0], [(c["eval_id"], case_stats(c)) for c in cases], wall))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
