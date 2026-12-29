"""假轉交防護：用 ADK 真的 Runner、真的工具跑整個流程，只有模型換成照劇本回話的假模型。

劇本裡的假轉交文字是 Qwen3.5-4B 在評測裡真的寫出來的（f06）。
"""
import asyncio
import re
from pathlib import Path

import pytest
from google.adk.agents import Agent
from google.adk.models.base_llm import BaseLlm
from google.adk.runners import InMemoryRunner
from google.genai import types

from support_agent import guard
from support_agent.agent import INSTRUCTION
from support_agent.tools import handoff_to_human, search_kb

FAKE_F06 = "知識庫中未找到關於「禮品包裝」的具體資訊。\n\n這個問題已轉交真人客服處理，轉交單號為：ticket_12345。"
OFFER = "文件沒有提到這部分，需要的話可以幫您轉真人客服。"


class ScriptLlm(BaseLlm):
    """每一回合：先查知識庫 → 看到查詢結果後回 `after_search` → 看到轉交結果後照實回報單號。"""
    after_search: str = FAKE_F06

    async def generate_content_async(self, llm_request, stream=False):
        last = llm_request.contents[-1]
        response = next((p.function_response for p in last.parts or [] if p.function_response), None)
        if response is None:
            question = last.parts[0].text
            part = types.Part.from_function_call(name="search_kb", args={"query": question})
        elif response.name == "search_kb":
            part = types.Part.from_text(text=self.after_search)
        else:
            part = types.Part.from_text(text=f"已轉交真人客服，單號 {response.response['ticket_id']}。")
        yield guard.LlmResponse(content=types.Content(role="model", parts=[part]))


def run(*questions, after_search=FAKE_F06):
    agent = Agent(name="support_agent", model=ScriptLlm(model="script", after_search=after_search),
                  instruction=INSTRUCTION, tools=[search_kb, handoff_to_human],
                  before_model_callback=guard.before_model, after_model_callback=guard.after_model)

    async def go():
        runner = InMemoryRunner(agent=agent, app_name="support")
        session = await runner.session_service.create_session(app_name="support", user_id="u")
        calls, finals = [], []
        for q in questions:
            texts = []
            message = types.Content(role="user", parts=[types.Part(text=q)])
            async for event in runner.run_async(user_id="u", session_id=session.id, new_message=message):
                for part in (event.content.parts if event.content else []) or []:
                    if part.function_call:
                        calls.append((part.function_call.name, part.function_call.args.get("reason")))
                    if part.text:
                        texts.append(part.text)
            finals.append(texts[-1])
        session = await runner.session_service.get_session(app_name="support", user_id="u", session_id=session.id)
        return calls, finals, session.state
    return asyncio.run(go())


def test_fake_handoff_becomes_a_real_one():
    calls, finals, state = run("你們有提供禮品包裝嗎")       # 會查到不相關的文件（和評測裡一樣）
    assert calls == [("search_kb", None), ("handoff_to_human", "kb_insufficient")]
    assert finals == ["已轉交真人客服，單號 H-0001。"]          # 客人看到的是真的單號，不是 ticket_12345
    assert [t["ticket_id"] for t in state["handoffs"]] == ["H-0001"]
    assert "temp:handoff_guard" not in state                  # 判斷用的暫存不會留在對話狀態裡


# 第三批全新題 x19、防護關閉的第 3 次：防護做好之後才出現、沒看過的假轉交（reports/4b-fresh3-guard-off-run3.md）
FAKE_X19 = ("目前知識庫中僅顯示台北倉庫會於 2 個工作天內出貨，未提及是否支持自取。\n\n這個問題需要進一步確認，已轉交真人客服處理。"
            "\n轉交單號：ticket_12345\n客服服務時間：週一至週五 9:00 到 18:00（台北時間）")


def test_unseen_fake_from_fresh3_is_caught_end_to_end():
    """防護設計時沒看過這段。重播它走完整個 Runner：要變成真的轉交、真的單號。"""
    calls, finals, state = run("台北倉庫可以自取嗎", after_search=FAKE_X19)
    assert calls == [("search_kb", None), ("handoff_to_human", "kb_insufficient")]
    assert finals == ["已轉交真人客服，單號 H-0001。"] and len(state["handoffs"]) == 1


def test_reason_is_not_in_kb_when_nothing_was_found():
    calls, _, _ = run("那可以幫我包成生日禮物嗎")             # 知識庫一份都查不到
    assert calls[-1] == ("handoff_to_human", "not_in_kb")


def test_can_be_switched_off_for_comparison(monkeypatch):
    monkeypatch.setenv("SUPPORT_AGENT_GUARD", "off")
    calls, finals, state = run("你們有提供禮品包裝嗎")
    assert calls == [("search_kb", None)] and finals == [FAKE_F06] and "handoffs" not in state


@pytest.mark.parametrize("answer", [
    "您的包裹已轉交物流公司配送，預計 2 天內送達。",
    "退款已轉給銀行處理，約 7 個工作天入帳。",
    "付款完成後頁面會已轉接到訂單明細。",
    "請提供退貨單號，我們會協助確認。",
    "物流單號 SF1234567 可以在官網查詢。",
])
def test_ordinary_answers_with_risky_wording_pass_through_end_to_end(answer):
    """防護會動手改回覆，所以誤判的代價高。這些正常回答走完整個 Runner 流程也不能被改成轉交。
    （第二批全新題的實際回答沒有用到這類說法，見 docs/eval-report.md）"""
    calls, finals, state = run("退款多久會到帳", after_search=answer)
    assert calls == [("search_kb", None)] and finals == [answer] and "handoffs" not in state


def test_offer_to_hand_off_is_left_alone():
    calls, finals, state = run("你們有提供禮品包裝嗎", after_search=OFFER)
    assert calls == [("search_kb", None)] and finals == [OFFER] and "handoffs" not in state


def test_each_turn_is_checked_on_its_own():
    """第一回合已經轉交過（H-0001），第二回合又假裝轉交：上一回合的轉交不能拿來當這一回合的藉口。"""
    calls, finals, state = run("你們有提供禮品包裝嗎", "那可以幫我包成生日禮物嗎")
    # 轉交原因也是每回合各自判斷：第一回合有查到（不相關的）文件，第二回合一份都沒查到
    assert [c for c in calls if c[0] == "handoff_to_human"] == [("handoff_to_human", "kb_insufficient"),
                                                                ("handoff_to_human", "not_in_kb")]
    assert finals == ["已轉交真人客服，單號 H-0001。", "已轉交真人客服，單號 H-0002。"]


@pytest.mark.parametrize("text,claims", [
    ("這個問題已轉交真人客服，轉交單號為 ticket_12345。", True),
    ("我已將您的問題轉交給真人客服處理。", True),            # g02 的實際寫法
    ("已經幫您轉接真人客服。", True),
    (OFFER, False),
    ("訂單號碼可以在我的訂單頁面查到。", False),
    ("出貨後可以用物流單號查詢包裹位置。", False),
    ("請提供貨運單號，我們會協助查詢。", False),
    # 審查時找到的誤判：對象不是人的「已轉交／轉給／轉接」，以及其他種類的「單號」
    ("您的包裹已轉交物流公司配送，預計 2 天內送達。", False),
    ("退款已轉給銀行處理，約 7 個工作天入帳。", False),
    ("付款完成後頁面會已轉接到訂單明細。", False),
    ("請提供退貨單號，我們會協助確認。", False),
    ("已轉交專人處理，請留意來電。", True),
    ("已經為您轉介客服同仁。", True),
    ("您的單號是 H-0001。", True),                          # 沒轉交卻報出單號
    ("物流單號 SF1234567 可以在官網查詢。", False),
    ("退貨單號是 RT-20391，請保留。", False),
    # 規則裡的每個對象（真人、客服、專人、專員、人員、同仁）和每個動詞（轉交、轉接、轉給、轉介）
    # 各有一句只靠它成立的說法。少了這幾句，從規則裡拿掉其中一個字，測試不會發現。
    ("已為您轉接真人，請稍候。", True),
    ("已轉交客服處理。", True),
    ("已轉給專員，會有人與您聯絡。", True),
    ("已經轉介相關人員處理。", True),
    ("已轉交負責同仁。", True),
    ("已經把您剛才所提出的問題轉交客服。", True),              # 「已經」後面還隔了 10 個字
    # 規則的範圍：中間最多隔幾個字、編號至少幾位數、哪些「單號」不算。這幾句把目前的範圍釘住，
    # 其中「不算」的句子有些其實是真的宣稱（隔太遠規則就抓不到）。要放寬或收緊，三個地方和這裡一起改。
    ("已把您今天提出的問題都轉交客服。", True),                     # 「已」和「轉」之間隔 10 個字：算
    ("已把您今天稍早提出的問題轉交客服。", False),                   # 隔 11 個字：不算
    ("已經把您今天稍早提出的問題轉交客服。", False),                  # 「已經」之後隔 11 個字：不算
    ("已轉交給負責此事的客服。", True),                         # 動詞和對象之間隔 6 個字：算
    ("已轉交給負責這件事的客服。", False),                       # 隔 7 個字：不算
    ("您的單號是 H-001。", True),                         # 單號後面的編號有 3 位數：算
    ("您的單號是 H-01。", False),                         # 只有 2 位數：不算
    ("您的訂單號：AB12345。", False),                      # 訂單號加編號不是轉交單號
    ("貨運單號 TW123456 可以在官網查詢。", False),              # 貨運單號加編號不是轉交單號
])
def test_claim_rule(text, claims):
    facts = {"handed_off": False}
    assert guard.fake_handoff(facts, [types.Part.from_text(text=text)]) is claims


def test_webhook_uses_the_same_rule():
    """同一條規則寫在兩個地方（這裡和 Go webhook），只改一邊就會在這裡失敗。評測的 handoff_claim 直接匯入這一條。"""
    source = (Path(__file__).parent.parent / "webhook" / "handler.go").read_text(encoding="utf-8")
    found = re.search(r"var claimsHandoff = regexp\.MustCompile\(`([^`]*)`\)", source)
    assert found, "webhook/handler.go 裡找不到 claimsHandoff 的規則"
    assert found.group(1) == guard.CLAIMS_HANDOFF.pattern


def test_partial_stream_chunks_are_not_converted():
    """串流的小段不處理，只處理完整回覆；否則一個回覆會被換成好幾次轉交。"""
    class Ctx:
        state = {guard.STATE_KEY: {"handed_off": False, "found_any": True, "question": "q"}}
    chunk = guard.LlmResponse(content=types.Content(role="model", parts=[types.Part.from_text(text=FAKE_F06)]), partial=True)
    assert guard.after_model(Ctx(), chunk) is None
    whole = chunk.model_copy(update={"partial": False})
    assert guard.after_model(Ctx(), whole).content.parts[0].function_call.name == "handoff_to_human"


def test_thinking_text_is_ignored():
    thought = types.Part(text="考慮要不要說已轉交", thought=True)
    assert guard.fake_handoff({"handed_off": False}, [thought, types.Part.from_text(text="每分鐘 60 次。")]) is False


def test_block_is_logged_with_a_question_hash_not_the_text(caplog):
    """log 要查得出擋了哪一題，但不能有客人原文。"""
    import json as _json
    caplog.set_level("WARNING", logger="support_agent")
    run("你們有提供禮品包裝嗎")
    events = [_json.loads(r.getMessage()) for r in caplog.records if "fake_handoff_blocked" in r.getMessage()]
    assert len(events) == 1 and events[0]["question_sha"] == guard.question_sha("你們有提供禮品包裝嗎")
    assert events[0]["invocation_id"] and "禮品包裝" not in caplog.text


def test_guard_events_maps_hashes_back_to_question_ids():
    from evals import guard_events as G
    result = {"eval_case_results": [
        {"eval_id": "f06_negative_handoff", "eval_metric_result_per_invocation": [
            {"actual_invocation": {"user_content": {"parts": [{"text": "你們有提供禮品包裝嗎"}]}}}]},
        {"eval_id": "f01_synonym_answer", "eval_metric_result_per_invocation": [
            {"actual_invocation": {"user_content": {"parts": [{"text": "收據弄丟了"}]}}}]}]}
    log = ('2026 WARNING support_agent {"event": "fake_handoff_blocked", "reason": "kb_insufficient", '
           f'"invocation_id": "e-1", "question_sha": "{guard.question_sha("你們有提供禮品包裝嗎")}"}}\n')
    events = G.blocked_events(log)
    assert G.describe(events, G.case_questions(result)) == "1 次：f06"
    assert G.describe([], {}) == "0 次"
