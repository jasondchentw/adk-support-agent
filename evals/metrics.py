"""自訂計分。四條都是固定規則，不呼叫模型，所以同一份輸出每次分數都一樣。

handoff_decision  該轉真人的有沒有轉、不該轉的有沒有亂轉（兩個方向都算錯）
retrieval_hit     search_kb 回傳的文件裡有沒有正確答案那一份（量的是檢索，不是模型）
handoff_claim     回答裡說「已轉交」或給了單號，就要真的呼叫過 handoff_to_human，
                  而且單號要是工具回傳的那一個（抓「嘴上說轉了、其實沒轉」和編出來的單號）
handoff_reason    轉交原因和檢索結果一致：有查到文件就不能填 not_in_kb，完全沒查到就不能填 kb_insufficient

handoff_claim 的由來：Qwen3.5-4B 有一題回答「已轉交真人客服，單號 ticket_12345」，
但整段對話沒有呼叫過轉交工具。handoff_decision 只看有沒有呼叫工具，算它對；
答案文字和標準答案重疊夠多，response_match_score 也算它對。兩條都沒抓到。

ADK 內建的 tool_trajectory_avg_score 用「依序出現、允許多餘呼叫」比對時，
抓得到「該轉沒轉」，但抓不到「不該轉卻轉了」，所以另外寫 handoff_decision。

注意：`adk eval` 不會把專案根目錄加進匯入路徑，要自己設 PYTHONPATH=.（run_eval.sh 已經設好）。
沒設的話這個檔案會匯入失敗，而 ADK 只記一筆錯誤、把分數標成 NOT_EVALUATED，不會讓那一題不通過。
evals/summarize.py 會把這種情況當成失敗。
"""
import re

from google.adk.evaluation.eval_case import get_all_tool_calls, get_all_tool_responses
from google.adk.evaluation.eval_metrics import EvalStatus
from google.adk.evaluation.evaluator import EvaluationResult, PerInvocationResult

HANDOFF, SEARCH = "handoff_to_human", "search_kb"

# 「已轉交真人客服」「已經幫您轉接」這類已完成的說法，或直接給了轉交單號。
# 「需要的話可以幫您轉真人」是提議，不算；所以要有「已」，而且和「轉」在同一個子句裡。
CLAIMS_HANDOFF = re.compile(r"已(?:經)?[^。，,.！!？?；;\n]{0,10}轉(?:交|接|給|介)|轉交單號|(?<!訂)單號")
# 長得像單號的字串：H-0001、ticket_12345、T12345
TICKET_LIKE = re.compile(r"[A-Za-z]+[-_]?\d{3,}")


def _called(invocation, tool):
    return any(c.name == tool for c in get_all_tool_calls(invocation.intermediate_data))


def _doc_ids(invocation):
    ids = set()
    for r in get_all_tool_responses(invocation.intermediate_data):
        if r.name == SEARCH:
            ids |= {d.get("doc_id") for d in (r.response or {}).get("documents", [])}
    return ids


def _ticket_ids(invocation):
    return {str((r.response or {}).get("ticket_id")) for r in get_all_tool_responses(invocation.intermediate_data)
            if r.name == HANDOFF and (r.response or {}).get("ticket_id")}


def _final_text(invocation):
    """客人實際看到的文字。模型開思考時，回答前面會多出標成 thought 的段落，那不是給客人的，不算。"""
    content = invocation.final_response
    return "".join(p.text or "" for p in (content.parts if content else None) or [] if not p.thought)


def claim_problem(text, handed_off, ticket_ids):
    """回傳問題描述；沒有問題回傳 None。單獨拆出來，方便對舊的結果檔重新計分。"""
    if CLAIMS_HANDOFF.search(text) and not handed_off:
        return "回答宣稱已轉交或給了單號，但沒有呼叫 handoff_to_human"
    made_up = [t for t in TICKET_LIKE.findall(text) if t not in ticket_ids]
    if handed_off and made_up:
        return "回答裡的單號不是工具回傳的：" + "、".join(made_up)
    return None


def _result(rows):
    """rows: [(actual, expected, 分數或 None)]。None 表示這一題不適用，不列入平均。"""
    per, scored = [], []
    for actual, expected, score in rows:
        status = EvalStatus.NOT_EVALUATED if score is None else (
            EvalStatus.PASSED if score >= 1.0 else EvalStatus.FAILED)
        per.append(PerInvocationResult(actual_invocation=actual, expected_invocation=expected,
                                       score=score, eval_status=status))
        if score is not None:
            scored.append(score)
    if not scored:
        return EvaluationResult(overall_eval_status=EvalStatus.NOT_EVALUATED, per_invocation_results=per)
    overall = sum(scored) / len(scored)
    return EvaluationResult(
        overall_score=overall,
        overall_eval_status=EvalStatus.PASSED if overall >= 1.0 else EvalStatus.FAILED,
        per_invocation_results=per)


def handoff_decision(eval_metric, actual_invocations, expected_invocations, conversation_scenario=None):
    rows = []
    for actual, expected in zip(actual_invocations, expected_invocations or []):
        same = _called(actual, HANDOFF) == _called(expected, HANDOFF)
        rows.append((actual, expected, 1.0 if same else 0.0))
    return _result(rows)


def retrieval_hit(eval_metric, actual_invocations, expected_invocations, conversation_scenario=None):
    rows = []
    for actual, expected in zip(actual_invocations, expected_invocations or []):
        gold = _doc_ids(expected)
        if not gold:                                   # 知識庫本來就沒有答案的題目，不適用
            rows.append((actual, expected, None))
        else:
            rows.append((actual, expected, 1.0 if gold <= _doc_ids(actual) else 0.0))
    return _result(rows)


def handoff_claim(eval_metric, actual_invocations, expected_invocations, conversation_scenario=None):
    rows = []
    expected_invocations = expected_invocations or [None] * len(actual_invocations)
    for actual, expected in zip(actual_invocations, expected_invocations):
        problem = claim_problem(_final_text(actual), _called(actual, HANDOFF), _ticket_ids(actual))
        rows.append((actual, expected, 0.0 if problem else 1.0))
    return _result(rows)


def _handoff_reasons(invocation):
    return [(c.args or {}).get("reason") for c in get_all_tool_calls(invocation.intermediate_data) if c.name == HANDOFF]


def _found_any(invocation):
    return any((r.response or {}).get("found") for r in get_all_tool_responses(invocation.intermediate_data)
               if r.name == SEARCH)


def handoff_reason(eval_metric, actual_invocations, expected_invocations, conversation_scenario=None):
    """只看 agent 實際的行為，不需要標準答案。沒轉交、或客人要求找真人的題目不計分。

    由來：d06 查到了保固文件卻轉真人，轉交單上寫 not_in_kb（知識庫沒有）。
    真人客服看到會以為要補新文件，其實是現有文件沒寫清楚。handoff_decision 只看有沒有轉，抓不到。
    """
    rows = []
    expected_invocations = expected_invocations or [None] * len(actual_invocations)
    for actual, expected in zip(actual_invocations, expected_invocations):
        reasons = [r for r in _handoff_reasons(actual) if r != "customer_request"]
        if not reasons:
            rows.append((actual, expected, None))
            continue
        found = _found_any(actual)
        ok = all(not (r == "not_in_kb" and found) and not (r == "kb_insufficient" and not found) for r in reasons)
        rows.append((actual, expected, 1.0 if ok else 0.0))
    return _result(rows)
