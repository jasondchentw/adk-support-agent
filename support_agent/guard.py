"""擋住「嘴上說轉了、其實沒轉」：模型回覆送出前檢查，宣稱已轉交卻沒呼叫轉交工具，就改成真的呼叫。

由來：Qwen3.5-4B 在評測裡會回「已轉交真人客服，轉交單號 ticket_12345」，但整個回合沒有呼叫
handoff_to_human，單號是編的（h19、f06、g02，見 docs/eval-report.md）。改指示、加轉交原因都沒有
穩定修好，所以改在程式裡擋：不靠模型自律。

做法：
  before_model_callback  每次呼叫模型前，看這一回合（客人最後一則訊息之後）已經發生什麼：
                         有沒有轉交過、查知識庫有沒有找到文件、客人問了什麼。存在 temp: 狀態（不會留到下一回合）。
  after_model_callback   模型回了純文字、文字宣稱已轉交、這一回合卻沒轉交過 → 把這個回覆換成一個
                         handoff_to_human 的工具呼叫。ADK 接著真的執行工具、開出真的單號，再讓模型
                         看到工具結果重新寫回覆。所以評測紀錄、轉交單和客人看到的單號會一致。

SUPPORT_AGENT_GUARD=off 可以關掉，用來比較開關前後的評測結果。
"""
import hashlib
import json
import logging
import os
import re

from google.adk.models.llm_response import LlmResponse
from google.genai import types

logger = logging.getLogger("support_agent")
HANDOFF, SEARCH = "handoff_to_human", "search_kb"
STATE_KEY = "temp:handoff_guard"

# 「已轉交真人客服」「已經幫您轉接客服」這類已完成、而且對象是人的說法，或直接寫「轉交單號」。
# - 要有「已」：「需要的話可以幫您轉真人」是提議，不算。
# - 轉的對象要是人（真人、客服、專人…）：防護會把回覆改成轉交，誤判就會把正常回答變成轉真人，
#   所以「包裹已轉交物流」「退款已轉給銀行」「頁面已轉接到訂單明細」都不能算。
# - 只寫「單號」不算：「訂單號碼」「物流單號」「退貨單號」都是正常的說法。但「單號」後面直接接一個
#   像單號的編號（「您的單號是 H-0001」）就算：沒有轉交卻報出單號，就是編出來的。
#   這段不用 lookbehind，Go 的正規表示式不支援，兩邊才能寫成一模一樣。
# 評測的 handoff_claim（evals/metrics.py）和 Go webhook 的檢查用的是同一條規則。
CLAIMS_HANDOFF = re.compile(
    r"已(?:經)?[^。，,.！!？?；;\n]{0,10}轉(?:交|接|給|介)[^。，,.！!？?；;\n]{0,6}(?:真人|客服|專人|專員|人員|同仁)"
    r"|轉交單號"
    r"|(?:^|[^訂流運貨])單號\s*(?:為|是|：|:)?\s*[A-Za-z]+[-_]?\d{3,}")


def question_sha(question):
    return hashlib.sha256(question.strip().encode("utf-8")).hexdigest()[:12]


def enabled():
    return os.environ.get("SUPPORT_AGENT_GUARD", "on").lower() != "off"


def turn_facts(contents):
    """只看這一回合：客人最後一則文字訊息之後的內容（工具結果也是 role=user，但沒有文字）。"""
    start, question = 0, ""
    for i, content in enumerate(contents or []):
        texts = [p.text for p in content.parts or [] if p.text and not p.thought]
        if content.role == "user" and texts:
            start, question = i, " ".join(texts)
    handed_off, found_any = False, False
    for content in (contents or [])[start:]:
        for p in content.parts or []:
            if p.function_call and p.function_call.name == HANDOFF:
                handed_off = True
            if p.function_response and p.function_response.name == SEARCH and (p.function_response.response or {}).get("found"):
                found_any = True
    return {"question": question, "handed_off": handed_off, "found_any": found_any}


def fake_handoff(facts, response_parts):
    """回傳 True 代表這個回覆是假轉交：純文字、宣稱已轉交、這一回合沒有轉交過。"""
    if facts.get("handed_off") or any(p.function_call for p in response_parts):
        return False
    text = "".join(p.text or "" for p in response_parts if not p.thought)
    return bool(CLAIMS_HANDOFF.search(text))


def before_model(callback_context, llm_request):
    callback_context.state[STATE_KEY] = turn_facts(llm_request.contents)
    return None


def after_model(callback_context, llm_response):
    # 串流時模型的回覆會分成很多小段送來，每一段都會經過這裡。只看完整的回覆，
    # 否則同一個回覆裡每一段寫到「已轉交」都會被換成一次工具呼叫，開出好幾張單。
    if not enabled() or not llm_response.content or llm_response.partial:
        return None
    facts = callback_context.state.get(STATE_KEY) or {}
    parts = llm_response.content.parts or []
    if not fake_handoff(facts, parts):
        return None
    reason = "kb_insufficient" if facts.get("found_any") else "not_in_kb"
    # 記對話編號和問題的雜湊，事後才查得到擋了哪一題；不記問題原文，log 常被很多人看到
    logger.warning(json.dumps({"event": "fake_handoff_blocked", "reason": reason,
                               "invocation_id": getattr(callback_context, "invocation_id", None),
                               "question_sha": question_sha(facts.get("question", ""))}, ensure_ascii=False))
    call = types.Part.from_function_call(name=HANDOFF, args={"question": facts.get("question", ""), "reason": reason})
    return LlmResponse(content=types.Content(role="model", parts=[call]), usage_metadata=llm_response.usage_metadata)
