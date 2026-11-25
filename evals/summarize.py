"""把 `adk eval` 存下來的結果整理成一張表。

`adk eval` 的畫面輸出有幾千行，而且自訂計分匯入失敗時只會標成 NOT_EVALUATED、不會算失敗。
這支程式做兩件事：印出每一題每個指標的結果，並在下面兩種情況回傳非 0：
  1. 有題目沒通過
  2. 有指標計分失敗（例如匯入不到）
另外，題目本身執行失敗（模型服務連不上時，adk eval 照樣跑完，但那一題沒有任何指標結果）會標成「執行失敗」；
全部題目都執行失敗時回傳 3、不寫報告，避免產生一份全部不過、看起來像模型很爛的假結果。

「計分失敗」和「這組題目剛好都不適用」（例如沒有任何一題轉真人，handoff_reason 就沒東西可算）
在結果檔裡長得一樣，都是 NOT_EVALUATED。只有 adk eval 的 log（run_eval.sh 存在 .eval.log）
會寫「Metric evaluation failed for metric `名稱`」，所以用 log 區分。沒有 log 時保守處理：全部不計分就當失敗。

用法（在專案根目錄）：python -m evals.summarize support_core [--md 報告.md]
結果檔在 support_agent/.adk/eval_history/，每跑一次 `adk eval` 多一個，這裡讀最新的那個。
"""
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HISTORY = os.path.join(ROOT, "support_agent", ".adk", "eval_history")
EVAL_LOG = os.path.join(ROOT, ".eval.log")
METRIC_ERROR = re.compile(r"Metric evaluation failed for metric `([^`]+)`")
PASSED, FAILED, NOT_EVALUATED, INFORMATIONAL = 1, 2, 3, 4      # ADK 的 EvalStatus
MARK = {PASSED: "過", FAILED: "不過", NOT_EVALUATED: "－"}


def latest(eval_set_id):
    files = glob.glob(os.path.join(HISTORY, f"*_{eval_set_id}_*.evalset_result.json"))
    if not files:
        sys.exit(f"找不到 {eval_set_id} 的結果，請先執行 adk eval（或 ./run_eval.sh）")
    path = max(files, key=os.path.getmtime)
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return path, (json.loads(data) if isinstance(data, str) else data)


def errored_metrics(log_text):
    """adk eval 的 log 裡計分失敗的指標名稱。"""
    return set(METRIC_ERROR.findall(log_text))


def summarize(result, log_text=None):
    """回傳的 never_ran 只含「計分失敗」的指標；not_applicable 是全部不適用、但沒有出錯的指標。"""
    cases = sorted(result["eval_case_results"], key=lambda c: c["eval_id"])
    metrics = []
    for case in cases:
        for m in case["overall_eval_metric_results"]:
            if m["eval_status"] != INFORMATIONAL and m["metric_name"] not in metrics:
                metrics.append(m["metric_name"])
    rows, tally = [], {m: {PASSED: 0, FAILED: 0, NOT_EVALUATED: 0} for m in metrics}
    for case in cases:
        by_name = {m["metric_name"]: m for m in case["overall_eval_metric_results"]}
        cells = []
        for name in metrics:
            status = by_name.get(name, {}).get("eval_status", NOT_EVALUATED)
            tally[name][status] += 1
            cells.append(MARK[status])
        final = "執行失敗" if not case["overall_eval_metric_results"] else MARK[int(case["final_eval_status"])]
        rows.append((case["eval_id"], final, cells))
    all_skipped = [m for m in metrics if tally[m][PASSED] + tally[m][FAILED] == 0]
    if log_text is None:
        never_ran, not_applicable = all_skipped, []
    else:
        errors = errored_metrics(log_text)
        never_ran = [m for m in metrics if m in errors]          # 有出錯就算，不管其他題有沒有算到
        not_applicable = [m for m in all_skipped if m not in errors]
    failed = sum(1 for c in cases if int(c["final_eval_status"]) != PASSED)
    return metrics, rows, tally, never_ran, failed, not_applicable


def all_crashed(result):
    cases = result["eval_case_results"]
    return bool(cases) and all(not c["overall_eval_metric_results"] for c in cases)


def render(eval_set_id, metrics, rows, tally, never_ran, failed, not_applicable=()):
    lines = [f"## {eval_set_id}：{len(rows) - failed}/{len(rows)} 題通過", "",
             "| 題目 | 結果 | " + " | ".join(metrics) + " |",
             "|---|---|" + "---|" * len(metrics)]
    lines += [f"| {eval_id} | {final} | " + " | ".join(cells) + " |" for eval_id, final, cells in rows]
    lines += ["", "| 指標 | 通過 | 不通過 | 不計分 |", "|---|---|---|---|"]
    lines += [f"| {m} | {tally[m][PASSED]} | {tally[m][FAILED]} | {tally[m][NOT_EVALUATED]} |" for m in metrics]
    if never_ran:
        lines += ["", "**計分失敗：" + "、".join(never_ran) + "**（請看 .eval.log 的錯誤訊息）"]
    if not_applicable:
        lines += ["", "這組題目都不適用（沒有出錯）：" + "、".join(not_applicable)]
    return "\n".join(lines) + "\n"


def main(argv):
    if not argv:
        sys.exit(__doc__)
    eval_set_id = argv[0]
    path, result = latest(eval_set_id)
    log_text = None
    if os.path.exists(EVAL_LOG) and os.path.getmtime(EVAL_LOG) >= os.path.getmtime(path) - 60:
        with open(EVAL_LOG, encoding="utf-8", errors="replace") as f:   # 只用同一次執行的 log
            log_text = f.read()
    if all_crashed(result):
        print(f"{eval_set_id}：所有題目都執行失敗，沒有產生報告。常見原因是模型服務沒開或網址不對，請看 .eval.log")
        return 3
    metrics, rows, tally, never_ran, failed, not_applicable = summarize(result, log_text)
    text = render(eval_set_id, metrics, rows, tally, never_ran, failed, not_applicable)
    print(text)
    print(f"（結果檔：{os.path.relpath(path, ROOT)}）")
    if "--md" in argv:
        with open(argv[argv.index("--md") + 1], "w", encoding="utf-8") as f:
            f.write(text)
    return 1 if failed or never_ran else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
