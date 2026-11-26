"""從 adk eval 的 log 找出假轉交防護擋下了哪幾題。

  python -m evals.guard_events 評測集名稱 [log 檔，預設 .eval.log]

防護的 log 只記問題的雜湊（不記原文），這裡把雜湊對回評測集裡的題目編號。
"""
import json
import re
import sys

from evals.summarize import latest
from support_agent.guard import question_sha

EVENT = re.compile(r"\{[^{}]*\"event\": \"fake_handoff_blocked\"[^{}]*\}")


def blocked_events(log_text):
    return [json.loads(m) for m in EVENT.findall(log_text)]


def case_questions(result):
    """{問題雜湊: 題目編號}，多輪題的每一輪都算。"""
    out = {}
    for case in result["eval_case_results"]:
        for per in case.get("eval_metric_result_per_invocation") or []:
            parts = ((per.get("actual_invocation") or {}).get("user_content") or {}).get("parts") or []
            text = "".join(p.get("text") or "" for p in parts)
            out[question_sha(text)] = case["eval_id"]
    return out


def describe(events, questions):
    if not events:
        return "0 次"
    ids = [questions.get(e.get("question_sha"), "（對不到題目）").split("_")[0] for e in events]
    return f"{len(events)} 次：" + "、".join(ids)


def main():
    eval_set = sys.argv[1]
    log_path = sys.argv[2] if len(sys.argv) > 2 else ".eval.log"
    with open(log_path, encoding="utf-8", errors="replace") as f:
        events = blocked_events(f.read())
    _, result = latest(eval_set)
    print(describe(events, case_questions(result)))


if __name__ == "__main__":
    main()
