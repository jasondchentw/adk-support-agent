"""規則版「模型」：不呼叫任何 LLM，照固定規則決定下一步。

規則（和 lab 的 P11 BM25 檢索器一樣，沒有看評測題調過）：
  客人提問          → 用原句呼叫 search_kb
  search_kb 有命中  → 直接把分數最高的那份文件當成回答
  search_kb 沒命中  → 呼叫 handoff_to_human
  轉交完成          → 回覆固定的轉交句

用途有兩個：
1. 對照組。真的模型要贏過這個規則版才算有用。
2. 不需要金鑰就能把 agent、工具、評測集和計分整條流程跑一遍（CI 用）。
"""
from typing import AsyncGenerator

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types


def _reply(*parts):
    usage = types.GenerateContentResponseUsageMetadata(
        prompt_token_count=0, candidates_token_count=0, total_token_count=0)   # 沒有呼叫模型，用量是 0
    return LlmResponse(content=types.Content(role="model", parts=list(parts)), usage_metadata=usage)


class BaselineLlm(BaseLlm):
    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        last = llm_request.contents[-1]
        question = ""
        for content in llm_request.contents:              # 最近一次客人說的話
            if content.role == "user":
                texts = [p.text for p in content.parts or [] if p.text]
                if texts:
                    question = " ".join(texts)
        responses = [p.function_response for p in last.parts or [] if p.function_response]

        if not responses:
            yield _reply(types.Part.from_function_call(name="search_kb", args={"query": question}))
            return
        fr = responses[-1]
        result = fr.response or {}
        if fr.name == "search_kb":
            if result.get("found"):
                yield _reply(types.Part.from_text(text=result["documents"][0]["text"]))
            else:
                yield _reply(types.Part.from_function_call(
                    name="handoff_to_human", args={"question": question, "reason": "not_in_kb"}))
            return
        yield _reply(types.Part.from_text(
            text=f"這個問題我無法從現有文件回答，已轉交真人客服（單號 {result.get('ticket_id')}）。"
                 f"{result.get('support_hours', '')}"))
