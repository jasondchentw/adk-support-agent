"""agent 的兩個工具：查知識庫、轉真人。

ADK 會把函式的型別標註和說明文字（docstring）轉成工具的定義交給模型，
所以這裡的說明文字就是「工具說明」，改它等於改 agent 的行為。
"""
import json
import logging
from typing import Literal

from google.adk.tools import ToolContext

from . import kb

logger = logging.getLogger("support_agent")
TOP_K = 3


def search_kb(query: str) -> dict:
    """查詢商店的客服知識庫。回答任何關於商店政策或服務的問題之前，都要先呼叫這個工具。

    Args:
      query: 用繁體中文寫的查詢關鍵字，盡量使用客人問題裡的名詞（例如「退款 期限」）。

    Returns:
      found 表示有沒有找到文件；documents 是最相關的幾份文件，每份有 doc_id、text 和 score。
      文件只是「最接近」的結果，不一定回答得了客人的問題，要自己讀內容判斷。
    """
    hits = kb.search(query, k=TOP_K)
    return {
        "found": bool(hits),
        "documents": [{"doc_id": d, "text": kb.CORPUS[d], "score": round(s, 3)} for d, s in hits],
    }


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
