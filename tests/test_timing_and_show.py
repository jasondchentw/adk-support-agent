"""時間統計和單題檢視：用手寫的小結果檔測，不需要真的跑評測。"""
from evals import show_case, timing


def part(**kw):
    return {"text": None, "function_call": None, "function_response": None, **kw}


CASE = {
    "eval_id": "d06_synonym_answer",
    "eval_metric_result_per_invocation": [{
        "actual_invocation": {
            "user_content": {"parts": [part(text="可以免費修嗎")]},
            "duration": 12.5, "model_duration": 10.0,
            "intermediate_data": {"invocation_events": [
                {"content": {"parts": [part(function_call={"name": "search_kb", "args": {"query": "保固"}})]},
                 "usage_metadata": {"prompt_token_count": 300, "candidates_token_count": 40,
                                    "thoughts_token_count": 25, "total_token_count": 340}},
                {"content": {"parts": [part(function_response={"name": "search_kb", "response": {"found": True}})]},
                 "usage_metadata": None},
                {"content": {"parts": [part(text="有 12 個月保固。")]},
                 "usage_metadata": {"prompt_token_count": 380, "candidates_token_count": 12, "total_token_count": 392}},
            ]},
            "final_response": {"parts": [part(text="有 12 個月保固。")]},
        },
        "expected_invocation": {"final_response": {"parts": [part(text="電子產品享有 12 個月保固。")]}},
    }],
}


def test_case_stats_adds_up_model_calls_only():
    stats = timing.case_stats(CASE)
    assert stats == {"seconds": 12.5, "model_seconds": 10.0, "calls": 2, "prompt": 680, "output": 52, "thoughts": 25}


def test_render_reports_speed_from_wall_clock():
    text = timing.render("support_core", [("d06", timing.case_stats(CASE))], wall_seconds=26)
    assert "| 輸出 token（含思考） | 52 |" in text
    assert "| 其中思考 token | 25 |" in text
    assert "| 整批輸出速度 | 2.0 token/秒 |" in text


def test_render_without_wall_clock_has_no_speed():
    assert "整批輸出速度" not in timing.render("support_core", [("d06", timing.case_stats(CASE))])


def test_show_case_lists_the_steps_in_order():
    lines = show_case.show(CASE).split("\n")
    assert lines == ["問題：可以免費修嗎", '呼叫：search_kb {"query": "保固"}', '回傳：{"found": true}',
                     "回答：有 12 個月保固。", "期望：電子產品享有 12 個月保固。"]


def test_show_case_separates_thinking_from_the_answer():
    case = {"eval_id": "x", "eval_metric_result_per_invocation": [{
        "actual_invocation": {
            "user_content": {"parts": [part(text="問題")]},
            "intermediate_data": {"invocation_events": []},
            "final_response": {"parts": [part(text="先想一下。", thought=True), part(text="\n\n答案。")]},
        },
        "expected_invocation": None,
    }]}
    assert show_case.show(case).split("\n") == ["問題：問題", "思考：先想一下。", "回答：答案。", "期望："]
