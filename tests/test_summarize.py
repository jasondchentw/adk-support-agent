from evals import summarize as S


def case(eval_id, final, **metrics):
    return {"eval_id": eval_id, "final_eval_status": final,
            "overall_eval_metric_results": [{"metric_name": k, "eval_status": v} for k, v in metrics.items()]}


def test_counts_and_failures():
    result = {"eval_case_results": [
        case("a", S.PASSED, handoff_decision=S.PASSED, retrieval_hit=S.NOT_EVALUATED, token_usage_v1=S.INFORMATIONAL),
        case("b", S.FAILED, handoff_decision=S.FAILED, retrieval_hit=S.PASSED, token_usage_v1=S.INFORMATIONAL),
    ]}
    metrics, rows, tally, never_ran, failed = S.summarize(result)
    assert metrics == ["handoff_decision", "retrieval_hit"]          # 只供參考的指標不列
    assert failed == 1 and never_ran == []
    assert tally["retrieval_hit"] == {S.PASSED: 1, S.FAILED: 0, S.NOT_EVALUATED: 1}


def test_metric_that_never_ran_is_flagged():
    """自訂計分匯入失敗時，ADK 把每一題都標成 NOT_EVALUATED 而且題目照樣通過"""
    result = {"eval_case_results": [
        case("a", S.PASSED, handoff_decision=S.NOT_EVALUATED, tool_trajectory_avg_score=S.PASSED),
        case("b", S.PASSED, handoff_decision=S.NOT_EVALUATED, tool_trajectory_avg_score=S.PASSED),
    ]}
    *_, never_ran, failed = S.summarize(result)
    assert failed == 0 and never_ran == ["handoff_decision"]
    assert "計分沒有執行" in S.render("x", *S.summarize(result))
