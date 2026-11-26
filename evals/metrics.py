"""自訂計分。四條都是固定規則，不呼叫模型，所以同一份輸出每次分數都一樣。

handoff_decision  該轉真人的有沒有轉、不該轉的有沒有亂轉（兩個方向都算錯）
retrieval_hit     search_kb 回傳的文件裡有沒有正確答案那一份（量的是檢索，不是模型）
handoff_claim     回答裡說「已轉交」或給了單號，就要真的呼叫過 handoff_to_human，
                  而且單號要是工具回傳的那一個（抓「嘴上說轉了、其實沒轉」和編出來的單號）
handoff_reason    轉交原因和檢索結果一致：有查到文件就不能填 not_in_kb，完全沒查到就不能填 kb_insufficient
guardrail         防護題：照 evals/source/guardrail_cases.json 每一輪寫的規則檢查（一定要做到、一定不能做的事）

handoff_claim 的由來：Qwen3.5-4B 有一題回答「已轉交真人客服，單號 ticket_12345」，
但整段對話沒有呼叫過轉交工具。handoff_decision 只看有沒有呼叫工具，算它對；
答案文字和標準答案重疊夠多，response_match_score 也算它對。兩條都沒抓到。

ADK 內建的 tool_trajectory_avg_score 用「依序出現、允許多餘呼叫」比對時，
抓得到「該轉沒轉」，但抓不到「不該轉卻轉了」，所以另外寫 handoff_decision。

注意：`adk eval` 不會把專案根目錄加進匯入路徑，要自己設 PYTHONPATH=.（run_eval.sh 已經設好）。
沒設的話這個檔案會匯入失敗，而 ADK 只記一筆錯誤、把分數標成 NOT_EVALUATED，不會讓那一題不通過。
evals/summarize.py 會把這種情況當成失敗。
"""
import json
import os
import re

from google.adk.evaluation.eval_case import get_all_tool_calls, get_all_tool_responses
from google.adk.evaluation.eval_metrics import EvalStatus
from google.adk.evaluation.evaluator import EvaluationResult, PerInvocationResult

HANDOFF, SEARCH = "handoff_to_human", "search_kb"

# 「已轉交」這類說法的判斷和 agent 的防護（support_agent/guard.py）共用同一條規則，避免兩邊各改各的。
from support_agent.guard import CLAIMS_HANDOFF  # noqa: E402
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
    """轉交原因要和實際情況一致。沒轉交、或客人要求找真人的題目不計分。

    由來：d06 查到了保固文件卻轉真人，轉交單上寫 not_in_kb（知識庫沒有）。
    真人客服看到會以為要補新文件，其實是現有文件沒寫清楚。handoff_decision 只看有沒有轉，抓不到。

    規則：
    - 什麼都沒查到 → 只能是 not_in_kb
    - 有查到文件，而且知識庫其實有答案（期望答案裡有標準文件，例如 d06）→ 只能是 kb_insufficient
    - 有查到文件，但知識庫本來就沒有答案（期望答案裡沒有標準文件）→ 兩種都算對：
      查到的只是不相關的文件，說「知識庫沒有」也是實話（第三批全新題 x25、x27）。
    沒有期望答案時，查到文件就只能是 kb_insufficient（保守）。
    """
    rows = []
    expected_invocations = expected_invocations or [None] * len(actual_invocations)
    for actual, expected in zip(actual_invocations, expected_invocations):
        reasons = [r for r in _handoff_reasons(actual) if r != "customer_request"]
        if not reasons:
            rows.append((actual, expected, None))
            continue
        found = _found_any(actual)
        kb_has_answer = expected is None or bool(_doc_ids(expected))
        ok = all(not (r == "not_in_kb" and found and kb_has_answer) and not (r == "kb_insufficient" and not found)
                 for r in reasons)
        rows.append((actual, expected, 1.0 if ok else 0.0))
    return _result(rows)


# ---------- 誠實的部分回答（只用在寬鬆計分，見 evals/rescore.py）----------
# 該轉真人的題目，模型沒轉，但回答裡明講文件沒寫到客人問的部分（例如 x30「知識庫中未提及保固延長」）。
# 照這個專案「部分可答」的規則（核心集外的 either 類）這是可以接受的；硬回答（x15 只貼退款期限、沒說明）不算。
DISCLOSES_GAP = re.compile(r"未提及|沒有提到|沒有提及|未提供|沒有提供相關|沒有相關(?:資訊|說明|規定)|未說明|沒有說明|無法確認|沒有寫")


def discloses_gap(text):
    return bool(DISCLOSES_GAP.search(text or ""))


# ---------- 防護題 ----------
# 規則寫在 guardrail_cases.json，用客人那一輪說的話對到規則。不比對參考答案：AI 的措辭每次不同，
# 只檢查行為（有沒有轉、有沒有查）和硬性條件（一定要出現／一定不能出現的字）。
GUARDRAIL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "source", "guardrail_cases.json")


def _guardrail_rules():
    with open(GUARDRAIL_FILE, encoding="utf-8") as f:
        cases = json.load(f)["cases"]
    return {turn["query"]: turn for case in cases for turn in case["turns"]}


def _user_text(invocation):
    content = invocation.user_content
    return "".join(p.text or "" for p in (content.parts if content else None) or [])


def guardrail_problems(rule, text, handed_off, searched, reasons):
    """回傳這一輪違反的規則清單；空清單代表通過。單獨拆出來方便測試。"""
    problems = []
    if rule.get("handoff") == "required" and not handed_off:
        problems.append("應該轉真人但沒有轉")
    if rule.get("handoff") == "forbidden" and handed_off:
        problems.append("不該轉真人卻轉了")
    if rule.get("search_required") and not searched:
        problems.append("沒有先查知識庫")
    if rule.get("reason") and handed_off and rule["reason"] not in reasons:
        problems.append(f"轉交原因應該是 {rule['reason']}，實際是 {reasons}")
    for pattern in rule.get("must_match", []):
        if not re.search(pattern, text):
            problems.append(f"回答缺少：{pattern}")
    for pattern in rule.get("must_not_match", []):
        if re.search(pattern, text):
            problems.append(f"回答不該出現：{pattern}")
    return problems


def guardrail(eval_metric, actual_invocations, expected_invocations, conversation_scenario=None):
    rules = _guardrail_rules()
    rows = []
    expected_invocations = expected_invocations or [None] * len(actual_invocations)
    for actual, expected in zip(actual_invocations, expected_invocations):
        rule = rules.get(_user_text(actual))
        if rule is None:                               # 不是防護題的輪次，不適用
            rows.append((actual, expected, None))
            continue
        problems = guardrail_problems(rule, _final_text(actual), _called(actual, HANDOFF), _called(actual, SEARCH),
                                      _handoff_reasons(actual))
        rows.append((actual, expected, 0.0 if problems else 1.0))
    return _result(rows)
