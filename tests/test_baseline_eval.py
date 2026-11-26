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


def test_real_import_failure_is_detected_from_the_adk_log():
    """summarize 靠 ADK log 的錯誤字句判斷計分失敗。ADK 改了字句就會悄悄失效，所以用真的 ADK 重現一次匯入失敗：
    不設 PYTHONPATH 時 adk eval 匯入不到 evals.metrics（README「寫的過程中發現的兩件事」第 1 點）。"""
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"} | {"SUPPORT_AGENT_MODEL": "baseline"}
    adk = os.path.join(os.path.dirname(sys.executable), "adk")
    done = subprocess.run(
        [adk if os.path.exists(adk) else "adk", "eval", "support_agent",
         "evals/support_fresh.evalset.json", "--config_file_path", "evals/config.json"],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=300)
    _, result = S.latest("support_fresh")
    *_, never_ran, _, _ = S.summarize(result, done.stdout + done.stderr)
    assert set(never_ran) == {"handoff_decision", "retrieval_hit", "handoff_claim", "handoff_reason"}


def test_baseline_fresh2_set():
    """第二批全新題：規則版關鍵字碰巧命中不相關的文件就直接回答，3 題該轉交的都失敗。"""
    _, rows, _, never_ran, _, not_applicable = run_baseline("support_fresh2", "evals/config.json")
    assert never_ran == [] and len(rows) == 6
    assert sorted(r[0] for r in rows if r[1] == "不過") == [
        "n01_unrelated_hit_handoff", "n02_unrelated_hit_handoff", "n03_unrelated_hit_handoff"]


def test_baseline_fresh3_set():
    """第三批全新題（30 題）：規則版查到任何文件就直接回答，所以 15 題「有查到文件、但該轉真人」的全部失敗；
    x11「客服幾點下班」最先命中的是改地址的文件。"""
    _, rows, _, never_ran, _, _ = run_baseline("support_fresh3", "evals/config.json")
    failed = sorted(r[0] for r in rows if r[1] == "不過")
    assert never_ran == [] and len(rows) == 30 and len(failed) == 16
    assert failed[0] == "x11_answer_answer" and all("handoff_docs_found" in f for f in failed[1:])


def test_run_eval_records_guard_blocks_in_the_report():
    """log 每次跑都會被覆蓋，所以防護擋下的次數要記進那一次的報告（QA 審查時發現說不清楚）。"""
    label = "pytest-guard-line"
    report = os.path.join(ROOT, "reports", f"{label}.md")
    env = {**os.environ, "SUPPORT_AGENT_MODEL": "baseline", "EVAL_LABEL": label, "SUPPORT_AGENT_GUARD": "off"}
    env["PATH"] = os.path.dirname(sys.executable) + os.pathsep + env.get("PATH", "")
    try:
        subprocess.run(["bash", "run_eval.sh", "fresh2"], cwd=ROOT, env=env, capture_output=True, text=True, timeout=300)
        text = open(report, encoding="utf-8").read()
        assert "假轉交防護（SUPPORT_AGENT_GUARD=off）這次擋下 0 次" in text
    finally:
        if os.path.exists(report):
            os.remove(report)
