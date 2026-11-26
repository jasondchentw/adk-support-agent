"""查完知識庫後，逐份判斷「這份文件有沒有回答到客人問的那一件事」，只把有回答的交給 agent。

由來：第三批全新題有 4 題該轉真人，模型卻每次都拿同主題、但沒回答到問題的文件來回答
（「退款會退到原本的信用卡嗎」→ 回答退款期限）。改指示（v2）沒有用，還讓 h23 答出文件沒寫的事，
所以改成在程式裡多一步檢查：判斷和寫回答分開，判斷時只看一份文件、只回答「有／沒有」。

SUPPORT_AGENT_VERIFY=on 才會啟用（評測比較完才決定要不要變成預設）。目前只支援本機模型
（hosted_vllm/ 等，經由 LiteLLM）；其他模型會跳過檢查、照原樣回傳文件，並在 log 寫一次 answer_check_disabled。
檢查本身失敗時（連線錯誤、回答看不懂）保留那份文件，也就是退回原本的行為，不會比現在更糟。
"""
import asyncio
import json
import logging
import os
import re

from .guard import question_sha

logger = logging.getLogger("support_agent")
LOCAL_PREFIXES = ("openai/", "hosted_vllm/", "ollama_chat/", "ollama/")

PROMPT = """你要判斷一份客服文件有沒有回答客人的問題。

客人的問題：{question}

文件：{document}

這份文件有沒有明確寫到客人問的那一件事？只是同一個主題、但沒有寫到客人問的那一點，算「沒有」。
只回答「有」或「沒有」，不要解釋。"""


_warned = False


def enabled():
    global _warned
    if os.environ.get("SUPPORT_AGENT_VERIFY", "off").lower() != "on":
        return False
    if _model().startswith(LOCAL_PREFIXES):
        return True
    if not _warned:                            # 設了 on 卻沒檢查，要讓人看得到，不然會以為有開
        logger.warning(json.dumps({"event": "answer_check_disabled", "reason": "not a local model",
                                   "model": _model() or "(unset)"}))
        _warned = True
    return False


def _model():
    return os.environ.get("SUPPORT_AGENT_MODEL", "")


async def _ask(prompt):
    """問模型，回傳文字。測試時會換掉這個函式。"""
    import litellm
    response = await litellm.acompletion(
        model=_model(), api_base=os.environ.get("SUPPORT_AGENT_API_BASE", "http://localhost:8000/v1"),
        messages=[{"role": "user", "content": prompt}], temperature=0, max_tokens=8,
        extra_body={"chat_template_kwargs": {"enable_thinking": False}})
    return response.choices[0].message.content or ""


VERDICT = re.compile(r"^(沒有|無|否|有|是)(?=$|[，,。.!！\s])")


def parse(text):
    """「有」→ True，「沒有」→ False，其他 → None（看不懂，保留文件）。
    只認整個詞：「無法判斷」「是否」「有沒有」都算看不懂，不能被當成「沒有」而濾掉文件。"""
    m = VERDICT.match((text or "").strip().strip("「」 "))
    if not m:
        return None
    return m.group(1) in ("有", "是")


async def answers(question, document):
    try:
        return parse(await _ask(PROMPT.format(question=question, document=document)))
    except Exception as e:                     # 檢查失敗就當作看不懂，保留文件
        logger.warning(json.dumps({"event": "answer_check_error", "error": type(e).__name__}))
        return None


async def filter_documents(question, documents):
    """回傳 (有回答的文件, 沒回答的 doc_id)。判斷不出來的文件保留。"""
    verdicts = await asyncio.gather(*(answers(question, d["text"]) for d in documents))
    kept = [d for d, v in zip(documents, verdicts) if v is not False]
    dropped = [d["doc_id"] for d, v in zip(documents, verdicts) if v is False]
    logger.info(json.dumps({"event": "answer_check", "kept": [d["doc_id"] for d in kept], "dropped": dropped,
                            "unclear": [d["doc_id"] for d, v in zip(documents, verdicts) if v is None],
                            "question_sha": question_sha(question)}))
    return kept, dropped
