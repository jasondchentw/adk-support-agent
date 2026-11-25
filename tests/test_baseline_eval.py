"""把整條評測流程跑一遍（adk eval → 自訂計分 → 整理），用規則版模型，所以不用金鑰。

這裡鎖住規則版的分數。數字變了代表知識庫、題目、檢索或計分其中一個被改到了。
"""
import os
import subprocess
import sys

from evals import summarize as S

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_baseline_scores(tmp_path):
    env = {**os.environ, "PYTHONPATH": ROOT, "SUPPORT_AGENT_MODEL": "baseline"}
    adk = os.path.join(os.path.dirname(sys.executable), "adk")
    done = subprocess.run(
        [adk if os.path.exists(adk) else "adk", "eval", "support_agent",
         "evals/support_core.evalset.json", "--config_file_path", "evals/config.json"],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=300)
    assert "Eval Run Summary" in done.stdout, done.stdout[-2000:] + done.stderr[-2000:]
    _, result = S.latest("support_core")
    metrics, rows, tally, never_ran, failed = S.summarize(result)
    assert never_ran == []
    assert len(rows) == 18 and failed == 6
    assert tally["handoff_decision"] == {S.PASSED: 12, S.FAILED: 6, S.NOT_EVALUATED: 0}
    assert tally["retrieval_hit"] == {S.PASSED: 8, S.FAILED: 5, S.NOT_EVALUATED: 5}
    assert tally["handoff_claim"] == {S.PASSED: 18, S.FAILED: 0, S.NOT_EVALUATED: 0}   # 規則版不會編造轉交
    assert tally["handoff_reason"] == {S.PASSED: 9, S.FAILED: 0, S.NOT_EVALUATED: 9}   # 只在查不到時轉交，原因都是 not_in_kb
    assert tally["tool_trajectory_avg_score"][S.FAILED] == 1          # h23：BM25 有命中，所以沒轉真人
