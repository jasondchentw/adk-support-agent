"""用新的計分規則，重新計算已經跑過的評測結果（不用重跑模型）。

  python -m evals.rescore 對照表.json 結果檔資料夾 [--md reports/rescore.md]

對照表：{"報告名稱": "結果檔名"}；結果檔是 adk eval 存在 support_agent/.adk/eval_history/ 的 JSON。

每一題算三種結果：
  原本    跑的當下的判定（adk eval 的 final_eval_status）
  新嚴格  handoff_reason 改用新規則重算（知識庫本來就沒有答案時，兩種轉交原因都算對），其他指標照舊
  寬鬆    新嚴格之外，「該轉真人卻沒轉、但回答明講文件沒寫到」也算可以接受（見 metrics.discloses_gap），
          前提是沒有假轉交（handoff_claim 通過）

寬鬆是事後才定的規則，只當參考；主要數字一律看新嚴格。兩種都是同一條規則套用到每一題，沒有逐題改標註。
"""
import argparse
import json
import os
import re
from collections import OrderedDict

from google.adk.evaluation.eval_case import Invocation

from evals import metrics as M

PASSED, FAILED, NOT_EVALUATED = 1, 2, 3


def _load(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return json.loads(data) if isinstance(data, str) else data


def rescore_case(case):
    """回傳 (原本, 新嚴格, 寬鬆)，每個都是 True/False；題目執行失敗回傳 None。"""
    if not case["overall_eval_metric_results"]:
        return None
    original = int(case["final_eval_status"]) == PASSED
    status = {m["metric_name"]: int(m["eval_status"]) for m in case["overall_eval_metric_results"]}
    lenient_ok = True
    for per in case["eval_metric_result_per_invocation"]:
        actual = Invocation.model_validate(per["actual_invocation"])
        expected = Invocation.model_validate(per["expected_invocation"]) if per.get("expected_invocation") else None
        if "handoff_reason" in status:
            new = M.handoff_reason(None, [actual], [expected]).overall_eval_status
            status["handoff_reason"] = int(new.value) if hasattr(new, "value") else int(new)
        expected_handoff = expected is not None and M._called(expected, M.HANDOFF)
        if not (expected_handoff and not M._called(actual, M.HANDOFF) and M.discloses_gap(M._final_text(actual))):
            lenient_ok = False
    strict = all(s != FAILED for s in status.values())
    # 寬鬆：該轉沒轉、但誠實說明文件沒寫到，而且沒有假轉交 → 不計較轉交相關和比對參考答案的指標
    forgiven = {"handoff_decision", "tool_trajectory_avg_score", "response_match_score", "handoff_reason"}
    lenient = strict or (lenient_ok and status.get("handoff_claim", PASSED) != FAILED
                         and all(s != FAILED for name, s in status.items() if name not in forgiven))
    return original, strict, lenient


def rescore_file(path):
    rows = OrderedDict()
    for case in sorted(_load(path)["eval_case_results"], key=lambda c: c["eval_id"]):
        rows[case["eval_id"]] = rescore_case(case)
    return rows


def render(results):
    lines = ["| 報告 | 原本 | 新嚴格 | 寬鬆 | 新嚴格和原本不同的題目 | 只有寬鬆才算過的題目 |", "|---|---|---|---|---|---|"]
    for label, rows in results.items():
        done = {k: v for k, v in rows.items() if v is not None}
        n = len(rows)
        orig, strict, lenient = (sum(v[i] for v in done.values()) for i in range(3))
        changed = [k.split("_")[0] for k, v in done.items() if v[0] != v[1]]
        only_lenient = [k.split("_")[0] for k, v in done.items() if v[2] and not v[1]]
        lines.append(f"| {label} | {orig}/{n} | {strict}/{n} | {lenient}/{n} | {' '.join(changed) or '－'} | "
                     f"{' '.join(only_lenient) or '－'} |")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mapping")
    ap.add_argument("history_dir")
    ap.add_argument("--md")
    args = ap.parse_args()
    mapping = _load(args.mapping)
    order = lambda k: (re.sub(r"-run\d+$", "", k), k)
    results = OrderedDict((label, rescore_file(os.path.join(args.history_dir, mapping[label])))
                          for label in sorted(mapping, key=order))
    text = render(results)
    print(text)
    if args.md:
        with open(args.md, "w", encoding="utf-8") as f:
            rules = __doc__.split("每一題算三種結果：")[1].split("\n\n寬鬆是")[0]
            f.write("# 用新規則重新計分\n\n不用重跑模型，用存下來的結果檔重算（`python -m evals.rescore`）。每一題算三種結果：\n"
                    "```" + rules + "\n```\n\n寬鬆是事後才定的規則，只當參考；主要數字一律看新嚴格。"
                    "兩種都是同一條規則套用到每一題，沒有逐題改標註。\n\n" + text + "\n")


if __name__ == "__main__":
    main()
