from evals import summarize as S


def case(eval_id, final, **metrics):
    return {"eval_id": eval_id, "final_eval_status": final,
            "overall_eval_metric_results": [{"metric_name": k, "eval_status": v} for k, v in metrics.items()]}


def test_counts_and_failures():
    result = {"eval_case_results": [
        case("a", S.PASSED, handoff_decision=S.PASSED, retrieval_hit=S.NOT_EVALUATED, token_usage_v1=S.INFORMATIONAL),
        case("b", S.FAILED, handoff_decision=S.FAILED, retrieval_hit=S.PASSED, token_usage_v1=S.INFORMATIONAL),
    ]}
    metrics, rows, tally, never_ran, failed, _ = S.summarize(result)
    assert metrics == ["handoff_decision", "retrieval_hit"]          # 只供參考的指標不列
    assert failed == 1 and never_ran == []
    assert tally["retrieval_hit"] == {S.PASSED: 1, S.FAILED: 0, S.NOT_EVALUATED: 1}


def test_metric_that_never_ran_is_flagged():
    """自訂計分匯入失敗時，ADK 把每一題都標成 NOT_EVALUATED 而且題目照樣通過"""
    result = {"eval_case_results": [
        case("a", S.PASSED, handoff_decision=S.NOT_EVALUATED, tool_trajectory_avg_score=S.PASSED),
        case("b", S.PASSED, handoff_decision=S.NOT_EVALUATED, tool_trajectory_avg_score=S.PASSED),
    ]}
    *_, never_ran, failed, _ = S.summarize(result)           # 沒有 log：保守當成失敗
    assert failed == 0 and never_ran == ["handoff_decision"]
    assert "計分失敗" in S.render("x", *S.summarize(result))


def test_log_separates_import_errors_from_not_applicable():
    result = {"eval_case_results": [
        {"eval_id": "a", "final_eval_status": 1, "overall_eval_metric_results": [
            {"metric_name": "handoff_reason", "eval_status": 3},
            {"metric_name": "handoff_decision", "eval_status": 3}]}]}
    log = "ERROR - Metric evaluation failed for metric `handoff_decision` for eval case id 'a' with following error"
    *_, never_ran, failed, not_applicable = S.summarize(result, log)
    assert never_ran == ["handoff_decision"]            # 匯入失敗：算失敗
    assert not_applicable == ["handoff_reason"]         # 只是這組題目都沒轉交：不算失敗


def test_error_counts_even_if_other_cases_scored():
    result = {"eval_case_results": [
        {"eval_id": "a", "final_eval_status": 1, "overall_eval_metric_results": [{"metric_name": "m", "eval_status": 1}]},
        {"eval_id": "b", "final_eval_status": 1, "overall_eval_metric_results": [{"metric_name": "m", "eval_status": 3}]}]}
    *_, never_ran, _, _ = S.summarize(result, "Metric evaluation failed for metric `m` for eval case id 'b'")
    assert never_ran == ["m"]


def test_cases_that_crashed_are_marked_and_all_crashed_is_detected():
    crashed = {"eval_id": "a", "final_eval_status": 2, "overall_eval_metric_results": []}
    ok = {"eval_id": "b", "final_eval_status": 1, "overall_eval_metric_results": [{"metric_name": "m", "eval_status": 1}]}
    assert S.all_crashed({"eval_case_results": [crashed]})
    assert not S.all_crashed({"eval_case_results": [crashed, ok]})
    _, rows, *_ = S.summarize({"eval_case_results": [crashed, ok]})
    assert rows[0][1] == "執行失敗" and rows[1][1] == "過"
