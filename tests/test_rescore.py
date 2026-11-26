"""重新計分工具：用規則版真的跑一次評測，再拿它的結果檔重算。"""
import json
import os

from google.adk.evaluation.eval_case import IntermediateData, Invocation
from google.genai import types

from evals import rescore as R
from evals import summarize as S
from tests.test_baseline_eval import run_baseline


def test_rescoring_a_real_result_file_keeps_unaffected_scores():
    run_baseline("support_fresh2", "evals/config.json")
    path, _ = S.latest("support_fresh2")
    rows = R.rescore_file(path)
    assert len(rows) == 6 and all(v is not None for v in rows.values())
    assert all(orig == strict for orig, strict, _ in rows.values())   # 規則版沒有轉交，handoff_reason 改規則不影響


def _case(answer, handed_off=False):
    q = types.Content(role="user", parts=[types.Part(text="保固可以延長嗎")])
    expected = Invocation(user_content=q, final_response=types.Content(role="model", parts=[types.Part(text="已轉交")]),
                          intermediate_data=IntermediateData(tool_uses=[
                              types.FunctionCall(name="search_kb", args={}),
                              types.FunctionCall(name="handoff_to_human", args={"reason": "not_in_kb"})]))
    uses = [types.FunctionCall(name="search_kb", args={})]
    if handed_off:
        uses.append(types.FunctionCall(name="handoff_to_human", args={"reason": "not_in_kb"}))
    actual = Invocation(user_content=q, final_response=types.Content(role="model", parts=[types.Part(text=answer)]),
                        intermediate_data=IntermediateData(tool_uses=uses, tool_responses=[
                            types.FunctionResponse(name="search_kb", response={"found": True, "documents": [{"doc_id": "warranty"}]})]))
    failed = [] if handed_off else ["handoff_decision", "tool_trajectory_avg_score"]
    metrics = [{"metric_name": m, "eval_status": 2 if m in failed else 1}
               for m in ("handoff_decision", "handoff_claim", "handoff_reason", "tool_trajectory_avg_score")]
    return {"eval_id": "x30", "final_eval_status": 2 if failed else 1, "overall_eval_metric_results": metrics,
            "eval_metric_result_per_invocation": [{"actual_invocation": json.loads(actual.model_dump_json()),
                                                   "expected_invocation": json.loads(expected.model_dump_json())}]}


def test_lenient_only_forgives_an_honest_partial_answer():
    honest = R.rescore_case(_case("電子產品享有 12 個月保固。知識庫中未提及保固延長的相關資訊。"))
    hard = R.rescore_case(_case("電子產品享有 12 個月保固，範圍為製造瑕疵。"))
    assert honest == (False, False, True)        # x30：嚴格算錯，寬鬆可以接受
    assert hard == (False, False, False)         # 硬回答：寬鬆也不算過


def test_reason_rule_change_is_applied_when_the_kb_has_no_answer():
    case = _case("這個問題已轉交真人客服，轉交單號 H-0001。", handed_off=True)
    case["final_eval_status"] = 2                 # 跑的當下：查到文件卻填 not_in_kb，算錯
    case["overall_eval_metric_results"][2]["eval_status"] = 2
    assert R.rescore_case(case) == (False, True, True)   # 知識庫本來就沒有答案，新規則兩種原因都算對
