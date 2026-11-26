"""從 adk eval 的 log 整理文件檢查（SUPPORT_AGENT_VERIFY=on）做了什麼。

  python -m evals.check_events 評測集名稱 [log 檔，預設 .eval.log]

每次查知識庫最多拿到 3 份文件，濾掉不相關的那幾份很正常，所以「有濾掉文件」的次數沒有意義。
這裡分成：文件全被濾掉（agent 拿不到文件，照工具說明會轉真人，但也可能換關鍵字再查一次）、
濾掉一部分、都保留，並列出文件全被濾掉過的題目。該回答的題目出現在清單裡，可能是誤濾（像 d07、x09），
也可能是一開始就沒查到對的文件，要看 log 和回答才知道。
log 只記問題的雜湊，這裡把雜湊對回評測集裡的題目編號。
"""
import json
import re
import sys

from evals.guard_events import case_questions
from evals.summarize import latest

EVENT = re.compile(r"\{[^{}]*\"event\": \"answer_check\"[^{}]*\}")


def check_events(log_text):
    return [json.loads(m) for m in EVENT.findall(log_text)]


def describe(events, questions, verify="off"):
    if not events:
        if verify.lower() == "on":
            return "設了 on 但一次都沒有檢查（模型不是本機模型？請看 .eval.log 的 answer_check_disabled）"
        return None
    all_dropped = [e for e in events if not e.get("kept")]
    partly = [e for e in events if e.get("kept") and e.get("dropped")]
    unclear = [e for e in events if e.get("unclear")]
    ids = []
    for e in all_dropped:
        qid = questions.get(e.get("question_sha"), "（對不到題目）").split("_")[0]
        if qid not in ids:
            ids.append(qid)
    line = (f"查詢 {len(events)} 次：文件全被濾掉 {len(all_dropped)} 次、濾掉一部分 {len(partly)} 次、"
            f"都保留 {len(events) - len(all_dropped) - len(partly)} 次；有判斷不出來的文件 {len(unclear)} 次")
    if ids:
        line += ("\n文件全被濾掉過的題目：" + "、".join(ids)
                 + "（該回答的題目出現在這裡：可能是誤濾，也可能是沒查到對的文件）")
    return line


def main():
    eval_set = sys.argv[1]
    log_path = sys.argv[2] if len(sys.argv) > 2 else ".eval.log"
    with open(log_path, encoding="utf-8", errors="replace") as f:
        events = check_events(f.read())
    import os
    verify = os.environ.get("SUPPORT_AGENT_VERIFY", "off")
    questions = case_questions(latest(eval_set)[1]) if events else {}
    out = describe(events, questions, verify)
    if out:
        print(out)


if __name__ == "__main__":
    main()
