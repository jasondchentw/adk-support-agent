"""agent 的兩個工具：查知識庫、轉真人。

ADK 會把函式的型別標註和說明文字（docstring）轉成工具的定義交給模型，
所以這裡的說明文字就是「工具說明」，改它等於改 agent 的行為。
"""
import json
import logging
from typing import Literal

from google.adk.tools import ToolContext

from . import answer_check, kb

logger = logging.getLogger("support_agent")
TOP_K = 3
NOTE_ALL_DROPPED = ("查到的文件經過檢查，都沒有回答到客人問的那一點（列在 not_answering）。"
                    "不要用它們回答，請轉交真人客服，原因填 kb_insufficient。")
NOTE_SOME_DROPPED = "not_answering 裡的文件經過檢查，沒有回答到客人問的那一點，只用 documents 裡的文件回答。"


async def search_kb(query: str, tool_context: ToolContext) -> dict:
    """查詢商店的客服知識庫。回答任何關於商店政策或服務的問題之前，都要先呼叫這個工具。

    Args:
      query: 用繁體中文寫的查詢關鍵字，盡量使用客人問題裡的名詞（例如「退款 期限」）。

    Returns:
      found 表示有沒有找到文件；documents 是最相關的幾份文件，每份有 doc_id、text 和 score。
      文件只是「最接近」的結果，不一定回答得了客人的問題，要自己讀內容判斷。
    """
    # 上面的說明每次都會給模型看，不管有沒有開文件檢查；只寫在說明裡的指示會改變預設行為
    # （曾經加過一句「沒回答就轉真人」，關掉檢查時 g03 也開始假轉交）。所以檢查的提示
    # 只放在「檢查真的濾掉文件」時的回傳結果裡（note），關掉檢查時模型看到的跟以前一樣。
    hits = kb.search(query, k=TOP_K)
    documents = [{"doc_id": d, "text": kb.CORPUS[d], "score": round(s, 3)} for d, s in hits]
    result = {"found": bool(hits), "documents": documents}
    if documents and answer_check.enabled():
        content = tool_context.user_content
        question = "".join(p.text or "" for p in (content.parts if content else None) or []) or query
        kept, dropped = await answer_check.filter_documents(question, documents)
        result["documents"] = kept
        if dropped:
            result["not_answering"] = dropped
            result["note"] = NOTE_ALL_DROPPED if not kept else NOTE_SOME_DROPPED
    return result


def handoff_to_human(
    question: str,
    reason: Literal["not_in_kb", "kb_insufficient", "customer_request"],
    tool_context: ToolContext,
) -> dict:
    """把客人的問題轉交給真人客服。

    兩種情況要呼叫：知識庫的文件沒有回答客人的問題，或客人明確要求找真人。
    知識庫已經能回答的問題不要轉交。

    reason 依實際情況填：
      not_in_kb         search_kb 每次都回傳 found 為 false，完全查不到文件
      kb_insufficient   有查到文件，但文件沒有回答客人的問題
      customer_request  客人明確要求找真人

    Args:
      question: 客人的原始問題，照原文填，不要改寫。
      reason: 轉交的原因。

    Returns:
      ticket_id 是轉交單號，support_hours 是真人客服的服務時間，回覆客人時要一起告知。
    """
    tickets = list(tool_context.state.get("handoffs", []))
    ticket = {"ticket_id": f"H-{len(tickets) + 1:04d}", "question": question, "reason": reason}
    tickets.append(ticket)
    tool_context.state["handoffs"] = tickets      # 存在對話狀態裡，之後可以換成真的工單系統
    # 一行 JSON：部署到 Cloud Run 之後，Cloud Logging 可以直接用欄位篩選
    logger.info(json.dumps({"event": "handoff", **ticket}, ensure_ascii=False))
    return {"status": "queued", "ticket_id": ticket["ticket_id"], "support_hours": kb.CORPUS["hours"]}
