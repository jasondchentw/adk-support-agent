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
import json
import logging
import os
import re

from google.adk.models.llm_response import LlmResponse
from google.genai import types

logger = logging.getLogger("support_agent")
HANDOFF, SEARCH = "handoff_to_human", "search_kb"
STATE_KEY = "temp:handoff_guard"

# 「已轉交真人客服」「已經幫您轉接」這類已完成的說法，或直接給了轉交單號。
# 「需要的話可以幫您轉真人」是提議，不算；所以要有「已」，而且和「轉」在同一個子句裡。
# 「訂單號碼」「物流單號」「貨運單號」不是轉交單號：防護會把回覆改成轉交，誤判的代價比評測高，所以排除。
# 評測的 handoff_claim（evals/metrics.py）用的是同一條規則。
CLAIMS_HANDOFF = re.compile(r"已(?:經)?[^。，,.！!？?；;\n]{0,10}轉(?:交|接|給|介)|轉交單號|(?<![訂流運])單號")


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
    if not enabled() or not llm_response.content:
        return None
    facts = callback_context.state.get(STATE_KEY) or {}
    parts = llm_response.content.parts or []
    if not fake_handoff(facts, parts):
        return None
    reason = "kb_insufficient" if facts.get("found_any") else "not_in_kb"
    logger.warning(json.dumps({"event": "fake_handoff_blocked", "reason": reason}, ensure_ascii=False))
    call = types.Part.from_function_call(name=HANDOFF, args={"question": facts.get("question", ""), "reason": reason})
    return LlmResponse(content=types.Content(role="model", parts=[call]), usage_metadata=llm_response.usage_metadata)
