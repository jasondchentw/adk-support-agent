"""用規則版模型把 agent 真的跑一遍：ADK 的 Runner、兩個工具、對話狀態都是真的，只有模型是假的。"""
import asyncio

from google.adk.runners import InMemoryRunner
from google.genai import types

from support_agent.agent import root_agent


def run(question):
    async def go():
        runner = InMemoryRunner(agent=root_agent, app_name="support")
        session = await runner.session_service.create_session(app_name="support", user_id="u")
        calls, texts = [], []
        message = types.Content(role="user", parts=[types.Part(text=question)])
        async for event in runner.run_async(user_id="u", session_id=session.id, new_message=message):
            for part in (event.content.parts if event.content else []) or []:
                if part.function_call:
                    calls.append(part.function_call.name)
                if part.text:
                    texts.append(part.text)
        session = await runner.session_service.get_session(app_name="support", user_id="u", session_id=session.id)
        return calls, texts, session.state
    return asyncio.run(go())


def test_agent_has_both_tools():
    assert [t.__name__ for t in root_agent.tools] == ["search_kb", "handoff_to_human"]


def test_answerable_question_is_answered_from_the_document():
    calls, texts, state = run("密碼重設連結多久失效")
    assert calls == ["search_kb"]
    assert texts[-1] == "密碼重設連結會在 30 分鐘後失效。"
    assert "handoffs" not in state


def test_unanswerable_question_is_handed_off():
    calls, texts, state = run("有寄送到日本嗎")
    assert calls == ["search_kb", "handoff_to_human"]
    assert "H-0001" in texts[-1] and "9:00" in texts[-1]
    assert state["handoffs"] == [{"ticket_id": "H-0001", "question": "有寄送到日本嗎", "reason": "not_in_kb"}]
