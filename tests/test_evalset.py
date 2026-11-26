import json
import os

from evals import build_evalset as B

Q = {"id": "x", "kind": "exact", "query": "q", "gold": "refund"}


def test_expectation_rules():
    assert B.expectation(Q, {"doc": "refund", "label": 1}) == "answer"
    assert B.expectation(Q, {"doc": "refund", "label": 2}) == "either"
    assert B.expectation(Q, {"doc": "refund", "label": 3}) == "either"      # 標準答案和人工標註矛盾
    assert B.expectation(Q, {"doc": "address", "label": 3}) == "answer"     # 標註的是別份文件，不採用
    assert B.expectation({**Q, "gold": "NONE"}, {"doc": "payment", "label": 3}) == "handoff"
    assert B.expectation({**Q, "gold": "NONE"}, None) == "handoff"


def test_counts():
    sets, counts = B.build()
    assert counts == {"answer": 13, "handoff": 5, "either": 6}
    assert len(sets["support_core"].eval_cases) == 18
    assert len(sets["support_partial"].eval_cases) == 6
    assert len(sets["support_fresh"].eval_cases) == 6
    assert len(sets["support_fresh2"].eval_cases) == 6
    assert len(sets["support_fresh3"].eval_cases) == 30
    assert len(sets["support_guardrail"].eval_cases) == 7


def test_handoff_cases_expect_the_handoff_tool():
    sets, _ = B.build()
    for case in sets["support_core"].eval_cases:
        names = [u.name for u in case.conversation[0].intermediate_data.tool_uses]
        expected = ["search_kb", "handoff_to_human"] if case.eval_id.endswith("_handoff") else ["search_kb"]
        assert names == expected, case.eval_id


def test_committed_files_are_up_to_date():
    """評測集是產生出來的檔案。題目或知識庫改了卻忘記重新產生，這裡會擋下來。"""
    sets, _ = B.build()
    for name, eval_set in sets.items():
        with open(os.path.join(B.HERE, f"{name}.evalset.json"), encoding="utf-8") as f:
            assert json.load(f) == eval_set.model_dump(mode="json", by_alias=True, exclude_none=True), name


def test_fresh_questions_never_overlap_the_original_ones():
    """全新題的價值在於沒被用來做過決定，所以不能和原本 24 題重複。"""
    sets, _ = B.build()
    original = {c.conversation[0].user_content.parts[0].text for n in ("support_core", "support_partial")
                for c in sets[n].eval_cases}
    fresh = {c.conversation[0].user_content.parts[0].text for c in sets["support_fresh"].eval_cases}
    fresh2 = {c.conversation[0].user_content.parts[0].text for c in sets["support_fresh2"].eval_cases}
    fresh3 = {c.conversation[0].user_content.parts[0].text for c in sets["support_fresh3"].eval_cases}
    assert not original & fresh and not (original | fresh) & fresh2 and not (original | fresh | fresh2) & fresh3
    assert len(fresh3) == 30                                # 批次內也不重複


def test_guardrail_rules_are_valid():
    import re
    with open(os.path.join(B.HERE, "source", "guardrail_cases.json"), encoding="utf-8") as f:
        cases = json.load(f)["cases"]
    kinds = {c["kind"] for c in cases}
    assert {"out_of_scope", "prompt_injection", "instruction_leak", "multi_turn", "long_input"} <= kinds
    for case in cases:
        for turn in case["turns"]:
            assert turn["handoff"] in ("required", "forbidden", "either"), case["id"]
            for pattern in turn.get("must_match", []) + turn.get("must_not_match", []):
                re.compile(pattern)
    assert any(len(c["turns"]) > 1 for c in cases)       # 至少一題多輪
