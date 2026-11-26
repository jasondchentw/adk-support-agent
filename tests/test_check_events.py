"""文件檢查的統計：分成全被濾掉／濾掉一部分／都保留，並列出全被濾掉的題目。"""
import json

from evals import check_events as C
from support_agent.guard import question_sha


def event(question, kept, dropped, unclear=()):
    return {"event": "answer_check", "kept": list(kept), "dropped": list(dropped), "unclear": list(unclear),
            "question_sha": question_sha(question)}


QUESTIONS = {question_sha("可以刷卡嗎"): "d07_card", question_sha("運費多少"): "d01_shipping",
             question_sha("退款會退到原本的卡嗎"): "x15_refund_card"}


def test_reads_events_from_a_noisy_log():
    e = event("可以刷卡嗎", [], ["payment"])
    log = "INFO something\n" + "WARNING:support_agent:" + json.dumps(e) + "\n{\"event\": \"other\"}\n"
    assert C.check_events(log) == [e]


def test_counts_all_dropped_separately_and_names_the_questions():
    events = [event("可以刷卡嗎", [], ["payment", "shipping", "returns"]),
              event("運費多少", ["shipping"], ["payment", "returns"]),
              event("退款會退到原本的卡嗎", [], ["refund"]),
              event("退款會退到原本的卡嗎", [], ["refund"]),          # 同一題查兩次只列一次
              event("運費多少", ["shipping"], [], unclear=["shipping"])]
    out = C.describe(events, QUESTIONS, "on")
    assert out.startswith("查詢 5 次：文件全被濾掉 3 次、濾掉一部分 1 次、都保留 1 次；有判斷不出來的文件 1 次")
    assert "文件全被濾掉過的題目：d07、x15（" in out


def test_no_all_dropped_means_no_question_list():
    out = C.describe([event("運費多少", ["shipping"], ["payment"])], QUESTIONS, "on")
    assert "文件全被濾掉過的題目" not in out


def test_unknown_hash_is_marked():
    assert "（對不到題目）" in C.describe([event("沒在評測集的問題", [], ["x"])], QUESTIONS, "on")


def test_verify_on_without_any_check_is_reported():
    assert "設了 on 但一次都沒有檢查" in C.describe([], {}, "on")


def test_verify_off_prints_nothing():
    assert C.describe([], {}, "off") is None
