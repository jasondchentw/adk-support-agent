"""印出某一題實際發生的事：問了什麼、呼叫了哪些工具、工具回了什麼、最後怎麼答。

用法（在專案根目錄）：python -m evals.show_case d06 [support_core]
讀的是該評測集最新一次 `adk eval` 的結果。
"""
import json
import sys

from .summarize import latest


def text_of(content):
    """只取客人看得到的文字；模型的思考（thought）另外用 thoughts_of 取。"""
    return "".join(p.get("text") or "" for p in (content or {}).get("parts") or [] if not p.get("thought")).strip()


def thoughts_of(content):
    return "".join(p.get("text") or "" for p in (content or {}).get("parts") or [] if p.get("thought")).strip()


def show(case_result):
    lines = []
    for inv in case_result["eval_metric_result_per_invocation"]:
        actual = inv["actual_invocation"]
        lines.append("問題：" + text_of(actual["user_content"]))
        for event in (actual.get("intermediate_data") or {}).get("invocation_events", []):
            for part in (event.get("content") or {}).get("parts") or []:
                if part.get("function_call"):
                    call = part["function_call"]
                    lines.append(f"呼叫：{call['name']} {json.dumps(call['args'], ensure_ascii=False)}")
                if part.get("function_response"):
                    lines.append("回傳：" + json.dumps(part["function_response"]["response"], ensure_ascii=False)[:400])
        thinking = thoughts_of(actual["final_response"])
        if thinking:
            lines.append("思考：" + thinking[:300])
        lines.append("回答：" + text_of(actual["final_response"]))
        lines.append("期望：" + text_of((inv.get("expected_invocation") or {}).get("final_response")))
    return "\n".join(lines)


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    case, eval_set_id = argv[0], (argv[1] if len(argv) > 1 else "support_core")
    _, result = latest(eval_set_id)
    matches = [c for c in result["eval_case_results"] if case in c["eval_id"]]
    if not matches:
        print(f"找不到題目 {case}。有的題目：" + "、".join(c["eval_id"] for c in result["eval_case_results"]))
        return 1
    for c in matches:
        print(f"== {c['eval_id']} ==")
        print(show(c))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
