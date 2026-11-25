from support_agent import tools


class FakeContext:
    def __init__(self):
        self.state = {}


def test_search_kb_returns_documents():
    out = tools.search_kb("取消訂單")
    assert out["found"] is True
    assert out["documents"][0]["doc_id"] == "cancel"
    assert set(out["documents"][0]) == {"doc_id", "text", "score"}
    assert len(out["documents"]) <= tools.TOP_K


def test_search_kb_miss():
    assert tools.search_kb("有寄送到日本嗎") == {"found": False, "documents": []}


def test_handoff_records_ticket_and_returns_hours():
    ctx = FakeContext()
    first = tools.handoff_to_human("有寄送到日本嗎", "not_in_kb", ctx)
    second = tools.handoff_to_human("我要找真人", "customer_request", ctx)
    third = tools.handoff_to_human("保固包含電池嗎", "kb_insufficient", ctx)
    assert first["ticket_id"] == "H-0001" and second["ticket_id"] == "H-0002" and third["ticket_id"] == "H-0003"
    assert "9:00" in first["support_hours"]
    assert [t["reason"] for t in ctx.state["handoffs"]] == ["not_in_kb", "customer_request", "kb_insufficient"]
    assert ctx.state["handoffs"][0]["question"] == "有寄送到日本嗎"
