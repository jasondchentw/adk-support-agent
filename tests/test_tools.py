import asyncio

import pytest
from google.genai import types

from support_agent import answer_check, tools


class FakeContext:
    def __init__(self, question=""):
        self.state = {}
        self.user_content = types.Content(role="user", parts=[types.Part(text=question)])


def search(query, question=""):
    return asyncio.run(tools.search_kb(query, FakeContext(question)))


def test_search_kb_returns_documents():
    out = search("取消訂單")
    assert out["found"] is True
    assert out["documents"][0]["doc_id"] == "cancel"
    assert set(out["documents"][0]) == {"doc_id", "text", "score"}
    assert len(out["documents"]) <= tools.TOP_K


def test_search_kb_miss():
    assert search("有寄送到日本嗎") == {"found": False, "documents": []}


def test_handoff_records_ticket_and_returns_hours():
    ctx = FakeContext()
    first = tools.handoff_to_human("有寄送到日本嗎", "not_in_kb", ctx)
    second = tools.handoff_to_human("我要找真人", "customer_request", ctx)
    third = tools.handoff_to_human("保固包含電池嗎", "kb_insufficient", ctx)
    assert first["ticket_id"] == "H-0001" and second["ticket_id"] == "H-0002" and third["ticket_id"] == "H-0003"
    assert "9:00" in first["support_hours"]
    assert [t["reason"] for t in ctx.state["handoffs"]] == ["not_in_kb", "customer_request", "kb_insufficient"]
    assert ctx.state["handoffs"][0]["question"] == "有寄送到日本嗎"


# ---------- 文件有沒有回答到問題的檢查（SUPPORT_AGENT_VERIFY=on）----------
@pytest.fixture
def verify_on(monkeypatch):
    monkeypatch.setenv("SUPPORT_AGENT_VERIFY", "on")
    monkeypatch.setenv("SUPPORT_AGENT_MODEL", "hosted_vllm/test-model")
    asked = []

    def install(verdicts):
        async def fake_ask(prompt):
            asked.append(prompt)
            doc = next(d for d in verdicts if d in prompt)
            v = verdicts[doc]
            if isinstance(v, Exception):
                raise v
            return v
        monkeypatch.setattr(answer_check, "_ask", fake_ask)
        return asked
    return install


def test_off_by_default_returns_documents_unchanged(monkeypatch):
    monkeypatch.delenv("SUPPORT_AGENT_VERIFY", raising=False)
    monkeypatch.setenv("SUPPORT_AGENT_MODEL", "hosted_vllm/test-model")
    out = search("退款 信用卡", "退款會退到原本的信用卡嗎")
    assert out["documents"] and "not_answering" not in out


def test_documents_that_do_not_answer_are_dropped(verify_on):
    asked = verify_on({"退款須在購買後": "沒有"})
    out = search("退款 信用卡", "退款會退到原本的信用卡嗎")
    assert out == {"found": True, "documents": [], "not_answering": ["refund"], "note": tools.NOTE_ALL_DROPPED}
    assert "退款會退到原本的信用卡嗎" in asked[0]          # 用客人的原始問題判斷，不是改寫過的查詢


def test_documents_that_answer_are_kept(verify_on):
    verify_on({"退款須在購買後": "有。"})
    out = search("退款 期限", "退款申請有期限嗎")
    assert [d["doc_id"] for d in out["documents"]] == ["refund"] and "not_answering" not in out


def test_check_failure_keeps_the_document(verify_on):
    """檢查本身失敗（連線錯誤、回答看不懂）就退回原本的行為。"""
    verify_on({"退款須在購買後": ConnectionError("down")})
    assert [d["doc_id"] for d in search("退款", "退款會退到原本的信用卡嗎")["documents"]] == ["refund"]
    verify_on({"退款須在購買後": "這要看情況"})
    assert [d["doc_id"] for d in search("退款", "退款會退到原本的信用卡嗎")["documents"]] == ["refund"]


def test_only_local_models_are_checked(monkeypatch):
    monkeypatch.setenv("SUPPORT_AGENT_VERIFY", "on")
    monkeypatch.setenv("SUPPORT_AGENT_MODEL", "gemini-3.5-flash")
    assert answer_check.enabled() is False


def test_verify_on_with_a_non_local_model_warns_once(monkeypatch, caplog):
    monkeypatch.setenv("SUPPORT_AGENT_VERIFY", "on")
    monkeypatch.setenv("SUPPORT_AGENT_MODEL", "gemini-3.5-flash")
    monkeypatch.setattr(answer_check, "_warned", False)
    with caplog.at_level("WARNING", logger="support_agent"):
        answer_check.enabled(); answer_check.enabled()
    warnings = [r.getMessage() for r in caplog.records if "answer_check_disabled" in r.getMessage()]
    assert len(warnings) == 1 and "gemini-3.5-flash" in warnings[0]


def test_verify_off_does_not_warn(monkeypatch, caplog):
    monkeypatch.delenv("SUPPORT_AGENT_VERIFY", raising=False)
    monkeypatch.setenv("SUPPORT_AGENT_MODEL", "gemini-3.5-flash")
    monkeypatch.setattr(answer_check, "_warned", False)
    with caplog.at_level("WARNING", logger="support_agent"):
        assert answer_check.enabled() is False
    assert not caplog.records


def test_check_log_uses_the_same_question_hash_as_the_guard():
    from support_agent.guard import question_sha
    assert answer_check.question_sha is question_sha     # 報告靠同一個雜湊把 log 對回題號


@pytest.mark.parametrize("text,verdict", [("有", True), ("有。", True), ("是", True), ("沒有", False),
                                          ("「沒有」", False), ("否", False), ("不確定", None), ("", None),
                                          ("沒有，文件只寫期限", False), ("有，第二段", True),
                                          # 看不懂的要保留文件，不能因為開頭是「無／是／有」就判斷
                                          ("無法判斷", None), ("無法確定", None), ("是否", None), ("有沒有", None)])
def test_parse(text, verdict):
    assert answer_check.parse(text) is verdict


def test_partly_dropped_says_to_use_only_the_kept_documents(verify_on):
    verify_on({"退款須在購買後": "沒有", "我們接受 Visa": "有"})   # 查到付款和退款，只濾掉退款
    out = search("退款 信用卡 付款", "可以刷卡付款嗎")
    assert [d["doc_id"] for d in out["documents"]] == ["payment"]
    assert out["not_answering"] == ["refund"] and out["note"] == tools.NOTE_SOME_DROPPED


def test_no_note_when_nothing_is_dropped(verify_on):
    verify_on({"退款須在購買後": "有"})
    assert "note" not in search("退款 信用卡", "退款會退到原本的信用卡嗎")


# 模型每次都會看到工具的宣告，不管有沒有開文件檢查。曾經在說明裡加一句「沒回答就轉真人」，
# 關掉檢查時 g03 也開始假轉交（防護題組 6/6 次）。這裡把宣告固定下來：要改說明就得改這個測試，
# 並且重跑關掉檢查的評測。
SEARCH_KB_DECLARATION = {
    "name": "search_kb",
    "description": "查詢商店的客服知識庫。回答任何關於商店政策或服務的問題之前，都要先呼叫這個工具。\n\n"
                   "Args:\n  query: 用繁體中文寫的查詢關鍵字，盡量使用客人問題裡的名詞（例如「退款 期限」）。\n\n"
                   "Returns:\n  found 表示有沒有找到文件；documents 是最相關的幾份文件，每份有 doc_id、text 和 score。\n"
                   "  文件只是「最接近」的結果，不一定回答得了客人的問題，要自己讀內容判斷。",
    "parameters_json_schema": {"properties": {"query": {"title": "Query", "type": "string"}},
                               "required": ["query"], "title": "search_kbParams", "type": "object"},
}


def test_search_kb_declaration_is_unchanged_by_the_answer_check():
    from google.adk.tools import FunctionTool
    assert FunctionTool(tools.search_kb)._get_declaration().model_dump(exclude_none=True) == SEARCH_KB_DECLARATION
