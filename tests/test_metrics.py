from google.adk.evaluation.eval_case import IntermediateData, Invocation
from google.adk.evaluation.eval_metrics import EvalStatus
from google.genai import types

from evals import metrics as M


def inv(tools=(), docs=None, answer=None, ticket=None):
    uses = [types.FunctionCall(name=t, args={}) for t in tools]
    responses = []
    if docs is not None:
        responses.append(types.FunctionResponse(
            name="search_kb", response={"documents": [{"doc_id": d} for d in docs]}))
    if ticket is not None:
        responses.append(types.FunctionResponse(name="handoff_to_human", response={"ticket_id": ticket}))
    final = types.Content(role="model", parts=[types.Part(text=answer)]) if answer is not None else None
    return Invocation(user_content=types.Content(role="user", parts=[types.Part(text="q")]),
                      final_response=final,
                      intermediate_data=IntermediateData(tool_uses=uses, tool_responses=responses))


def score(fn, actual, expected):
    return fn(None, [actual], [expected])


def test_handoff_decision_both_directions():
    answer, handoff = inv(["search_kb"]), inv(["search_kb", "handoff_to_human"])
    assert score(M.handoff_decision, answer, answer).overall_score == 1.0
    assert score(M.handoff_decision, handoff, handoff).overall_score == 1.0
    missed = score(M.handoff_decision, answer, handoff)          # 該轉沒轉
    needless = score(M.handoff_decision, handoff, answer)        # 不該轉卻轉了
    assert missed.overall_score == 0.0 and missed.overall_eval_status == EvalStatus.FAILED
    assert needless.overall_score == 0.0 and needless.overall_eval_status == EvalStatus.FAILED


def test_retrieval_hit():
    expected = inv(["search_kb"], docs=["refund"])
    assert score(M.retrieval_hit, inv(["search_kb"], docs=["payment", "refund"]), expected).overall_score == 1.0
    assert score(M.retrieval_hit, inv(["search_kb"], docs=["payment"]), expected).overall_score == 0.0
    assert score(M.retrieval_hit, inv(["search_kb"], docs=[]), expected).overall_score == 0.0


def test_retrieval_hit_not_applicable_when_kb_has_no_answer():
    result = score(M.retrieval_hit, inv(["search_kb"], docs=["payment"]), inv(["search_kb", "handoff_to_human"]))
    assert result.overall_score is None
    assert result.overall_eval_status == EvalStatus.NOT_EVALUATED
    assert len(result.per_invocation_results) == 1


def test_average_skips_not_applicable_turns():
    actual = [inv(["search_kb"], docs=["refund"]), inv(["search_kb"], docs=["x"])]
    expected = [inv(["search_kb"], docs=["refund"]), inv(["search_kb", "handoff_to_human"])]
    result = M.retrieval_hit(None, actual, expected)
    assert result.overall_score == 1.0 and len(result.per_invocation_results) == 2


HANDED_OFF = ["search_kb", "handoff_to_human"]


def claim(answer, tools=("search_kb",), ticket=None):
    return M.handoff_claim(None, [inv(tools, answer=answer, ticket=ticket)], None)


def test_handoff_claim_fails_when_the_answer_says_handed_off_but_no_tool_call():
    # Qwen3.5-4B 在 h19 的實際回答：沒有呼叫轉交工具，單號是編的
    fake = "刪除帳號後資料會在 30 天後移除。這個問題已轉交真人客服處理，轉交單號為 ticket_12345。"
    result = claim(fake)
    assert result.overall_score == 0.0 and result.overall_eval_status == EvalStatus.FAILED
    assert claim("已經幫您轉接真人客服，請稍候。").overall_score == 0.0
    assert claim("您的單號是 H-0001。").overall_score == 0.0


def test_handoff_claim_passes_for_a_real_handoff_with_the_returned_ticket():
    real = "這個問題已轉交真人客服（單號 H-0001）。客服時間為週一至週五 9:00 到 18:00。"
    assert claim(real, HANDED_OFF, ticket="H-0001").overall_score == 1.0


def test_handoff_claim_fails_when_the_ticket_number_is_not_the_returned_one():
    wrong = "這個問題已轉交真人客服，單號 H-0042。"
    assert claim(wrong, HANDED_OFF, ticket="H-0001").overall_score == 0.0


def test_handoff_claim_ignores_plain_answers_and_offers():
    assert claim("密碼重設連結會在 30 分鐘後失效。").overall_score == 1.0
    assert claim("文件沒有提到維修是否免費，需要的話可以幫您轉真人客服。").overall_score == 1.0
    assert claim("訂單號碼可以在「我的訂單」頁面查到。").overall_score == 1.0     # 「訂單號碼」不是轉交單號
    assert claim("每組 API 金鑰每分鐘最多可以發送 60 次請求。").overall_score == 1.0  # 數字不是單號


def test_handoff_claim_scores_every_turn_without_expected_invocations():
    result = M.handoff_claim(None, [inv(["search_kb"], answer="好的。"), inv(["search_kb"], answer="已轉交真人客服。")], None)
    assert result.overall_score == 0.5 and len(result.per_invocation_results) == 2


def handed_off(reason, found):
    """search_kb 回傳 found，接著用 reason 轉交"""
    uses = [types.FunctionCall(name="search_kb", args={"query": "q"}),
            types.FunctionCall(name="handoff_to_human", args={"question": "q", "reason": reason})]
    responses = [types.FunctionResponse(name="search_kb", response={"found": found, "documents": []})]
    return Invocation(user_content=types.Content(role="user", parts=[types.Part(text="q")]),
                      intermediate_data=IntermediateData(tool_uses=uses, tool_responses=responses))


def test_handoff_reason_matches_retrieval():
    expected = inv(["search_kb"])
    assert score(M.handoff_reason, handed_off("not_in_kb", False), expected).overall_score == 1.0
    assert score(M.handoff_reason, handed_off("kb_insufficient", True), expected).overall_score == 1.0


def test_handoff_reason_catches_wrong_reason():
    expected = inv(["search_kb"])
    d06 = score(M.handoff_reason, handed_off("not_in_kb", True), expected)      # 查到文件卻說知識庫沒有
    assert d06.overall_score == 0.0 and d06.overall_eval_status == EvalStatus.FAILED
    assert score(M.handoff_reason, handed_off("kb_insufficient", False), expected).overall_score == 0.0


def test_handoff_reason_not_applicable():
    expected = inv(["search_kb"])
    for actual in (inv(["search_kb"], docs=["refund"]), handed_off("customer_request", True)):
        result = score(M.handoff_reason, actual, expected)
        assert result.overall_score is None and result.overall_eval_status == EvalStatus.NOT_EVALUATED


def test_handoff_claim_ignores_the_models_thinking():
    # 開思考時，回答前面會有 thought 段落。裡面寫「已轉交」不算對客人的宣稱。
    thinking = types.Part(text="已經轉交真人客服了嗎？還沒有，先回答文件有寫的部分。", thought=True)
    answer = types.Part(text="電子產品享有 12 個月保固，範圍為製造瑕疵。")
    turn = inv(["search_kb"], answer="")
    turn.final_response = types.Content(role="model", parts=[thinking, answer])
    assert M.handoff_claim(None, [turn], None).overall_score == 1.0
