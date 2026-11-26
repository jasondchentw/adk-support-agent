import os
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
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


def test_instruction_v2_only_changes_the_partial_answer_rule():
    """v2 是實驗：只換掉「部分回答」那一條，其他規則一字不差，比較才公平。"""
    from support_agent import agent as A
    v1, v2 = A.INSTRUCTION.splitlines(), A.INSTRUCTION_V2.splitlines()
    removed = [line for line in v1 if line not in v2]
    assert removed == ["- 文件只回答了一部分時，回答文件有寫的部分，並說明哪一部分文件沒有提到。"]
    assert all(line in v2 for line in v1 if line not in removed)
    assert "只是同一個主題不算" in A.INSTRUCTION_V2 and "不能推論成「沒有」" in A.INSTRUCTION_V2


def test_instruction_v2_examples_are_not_eval_questions():
    """指示裡的範例如果就是考題，評測分數會虛高。範例的關鍵詞不能出現在任何評測題目裡。"""
    import glob
    import json
    queries = []
    for path in glob.glob(os.path.join(ROOT, "evals", "source", "*.json")):
        data = json.load(open(path, encoding="utf-8"))
        if isinstance(data, dict) and "cases" in data:
            queries += [t["query"] for c in data["cases"] for t in c["turns"]]
        elif isinstance(data, dict) and "questions" in data:
            queries += [q["query"] for q in data["questions"]]
        elif isinstance(data, list):
            queries += [q["query"] for q in data if isinstance(q, dict) and "query" in q]
    assert len(queries) > 70
    for term in ("離島", "出貨時間", "LINE 客服"):
        assert not [q for q in queries if term in q], term


def test_instruction_version_is_selected_by_env(monkeypatch):
    import importlib
    from support_agent import agent as A
    monkeypatch.setenv("SUPPORT_AGENT_INSTRUCTION", "v2")
    assert importlib.reload(A).root_agent.instruction == A.INSTRUCTION_V2
    monkeypatch.setenv("SUPPORT_AGENT_INSTRUCTION", "v9")
    with pytest.raises(ValueError):
        importlib.reload(A)
    monkeypatch.delenv("SUPPORT_AGENT_INSTRUCTION")
    assert importlib.reload(A).root_agent.instruction == A.INSTRUCTION
