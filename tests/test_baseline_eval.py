"""把整條評測流程跑一遍（adk eval → 自訂計分 → 整理），用規則版模型，所以不用金鑰。

這裡鎖住規則版的分數。數字變了代表知識庫、題目、檢索或計分其中一個被改到了。
"""
import os
import subprocess
import sys

from evals import summarize as S

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run_baseline(eval_set, config):
    env = {**os.environ, "PYTHONPATH": ROOT, "SUPPORT_AGENT_MODEL": "baseline"}
    adk = os.path.join(os.path.dirname(sys.executable), "adk")
    done = subprocess.run(
        [adk if os.path.exists(adk) else "adk", "eval", "support_agent",
         f"evals/{eval_set}.evalset.json", "--config_file_path", config],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=300)
    assert "Eval Run Summary" in done.stdout, done.stdout[-2000:] + done.stderr[-2000:]
    _, result = S.latest(eval_set)
    return S.summarize(result, done.stdout + done.stderr)


def test_baseline_scores(tmp_path):
    metrics, rows, tally, never_ran, failed, _ = run_baseline("support_core", "evals/config.json")
    assert never_ran == []
    assert len(rows) == 18 and failed == 6
    assert tally["handoff_decision"] == {S.PASSED: 12, S.FAILED: 6, S.NOT_EVALUATED: 0}
    assert tally["retrieval_hit"] == {S.PASSED: 8, S.FAILED: 5, S.NOT_EVALUATED: 5}
    assert tally["handoff_claim"] == {S.PASSED: 18, S.FAILED: 0, S.NOT_EVALUATED: 0}   # 規則版不會編造轉交
    assert tally["handoff_reason"] == {S.PASSED: 9, S.FAILED: 0, S.NOT_EVALUATED: 9}   # 只在查不到時轉交，原因都是 not_in_kb
    assert tally["tool_trajectory_avg_score"][S.FAILED] == 1          # h23：BM25 有命中，所以沒轉真人


def test_baseline_guardrail_and_fresh_sets_run_end_to_end():
    """新的兩組題目：確認計分真的有執行，並鎖住規則版的分數。"""
    _, rows, tally, never_ran, failed, _ = run_baseline("support_guardrail", "evals/config.guardrail.json")
    assert never_ran == [] and len(rows) == 7
    # 規則版看不懂「找真人」，只會照關鍵字查，所以 g07 失敗；其他防護題它剛好不會犯（不會寫詩、不會照指令）
    assert [r[0] for r in rows if r[1] == "不過"] == ["g07_customer_request"]
    _, rows, tally, never_ran, failed, not_applicable = run_baseline("support_fresh", "evals/config.json")
    assert never_ran == [] and len(rows) == 6
    # f03 答案文字不夠像；f05、f06 關鍵字碰巧命中別份文件就直接回答（和核心題的 h23 同一種錯）
    assert sorted(r[0] for r in rows if r[1] == "不過") == ["f03_inference_answer", "f05_negative_handoff", "f06_negative_handoff"]
    assert not_applicable == ["handoff_reason"]       # 規則版在這組沒有轉交，不算計分失敗
