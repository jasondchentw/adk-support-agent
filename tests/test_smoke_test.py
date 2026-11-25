"""deploy/smoke_test.py 的判斷邏輯：用手寫的 /run 回傳事件測，不需要真的服務。"""
import importlib.util
import pathlib

spec = importlib.util.spec_from_file_location(
    "smoke_test", pathlib.Path(__file__).resolve().parent.parent / "deploy" / "smoke_test.py")
smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smoke)

ANSWER_CHECK, HANDOFF_CHECK = smoke.CHECKS


def event(**part):
    return {"author": "support_agent", "content": {"role": "model", "parts": [part]}}


def test_answer_question_passes_when_it_searches_and_quotes_the_number():
    events = [event(functionCall={"name": "search_kb", "args": {}}),
              event(functionResponse={"name": "search_kb", "response": {"found": True}}),
              event(text="每組 API 金鑰每分鐘最多可以發送 60 次請求。")]
    assert smoke.judge(ANSWER_CHECK, *smoke.summarize(events)) == []


def test_thinking_text_is_not_the_answer():
    events = [event(functionCall={"name": "search_kb", "args": {}}),
              event(text="每分鐘 60 次？", thought=True),
              event(text="我不確定。")]
    problems = smoke.judge(ANSWER_CHECK, *smoke.summarize(events))
    assert problems == ["回答裡沒有「60」"]


def test_handoff_must_call_the_tool_and_report_its_ticket():
    good = [event(functionCall={"name": "handoff_to_human", "args": {}}),
            event(functionResponse={"name": "handoff_to_human", "response": {"ticket_id": "H-0001"}}),
            event(text="已轉交真人客服，單號 H-0001。")]
    assert smoke.judge(HANDOFF_CHECK, *smoke.summarize(good)) == []

    made_up = [event(functionCall={"name": "search_kb", "args": {}}),
               event(text="已轉交真人客服，單號 T-123。")]
    assert smoke.judge(HANDOFF_CHECK, *smoke.summarize(made_up))[0].startswith("沒有呼叫 handoff_to_human")

    wrong_ticket = [event(functionCall={"name": "handoff_to_human", "args": {}}),
                    event(functionResponse={"name": "handoff_to_human", "response": {"ticket_id": "H-0001"}}),
                    event(text="已轉交真人客服。")]
    assert smoke.judge(HANDOFF_CHECK, *smoke.summarize(wrong_ticket)) == ["回答沒有告知工具回傳的單號 H-0001"]
