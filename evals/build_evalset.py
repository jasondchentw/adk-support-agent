"""把 lab 的題目（source/questions.json）和人工標註（source/answer_labels.json）轉成 ADK 的評測集。

每一題先決定「期望的行為」：
  answer   知識庫有答案，應該回答，不該轉真人
  handoff  知識庫沒有答案，應該轉真人
  either   文件只回答了一部分，或題目的標準答案和人工標註不一致。回答或轉真人都說得通，
           所以不放進核心評測集，另外放一份，只檢查「有沒有查知識庫」和「有沒有捏造」。

判斷規則：
  人工標註是 2（只能回答一部分）                          → either
  標註的文件就是標準答案那一份，但標註是 3（文件不能回答）  → either（兩份資料互相矛盾）
  標準答案是 NONE                                         → handoff
  其他                                                    → answer

輸出：
  support_core.evalset.json     answer + handoff
  support_partial.evalset.json  either

用法（在專案根目錄）：python -m evals.build_evalset
"""
import json
import os

from google.adk.evaluation.eval_case import EvalCase, IntermediateData, Invocation
from google.adk.evaluation.eval_set import EvalSet
from google.genai import types

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
HANDOFF_REFERENCE = "這個問題已轉交真人客服處理。客服時間為週一至週五 9:00 到 18:00（台北時間）。"


def _load(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as f:
        return json.load(f)


def expectation(question, label):
    """label 是 answer_labels.json 裡這一題的 {"doc":…, "label":…}，沒有標註就是 None"""
    if label and label["label"] == 2:
        return "either"
    if label and label["label"] == 3 and label["doc"] == question["gold"]:
        return "either"
    return "handoff" if question["gold"] == "NONE" else "answer"


def to_case(question, expect, corpus):
    q, gold = question["query"], question["gold"]
    uses = [types.FunctionCall(name="search_kb", args={"query": q})]
    responses = []
    if gold != "NONE":
        # 期望的工具回傳：正確答案那一份文件有被找到。retrieval_hit 用它判斷檢索有沒有命中。
        responses.append(types.FunctionResponse(name="search_kb", response={
            "found": True, "documents": [{"doc_id": gold, "text": corpus[gold]}]}))
    if expect == "handoff":
        uses.append(types.FunctionCall(name="handoff_to_human", args={"question": q, "reason": "not_in_kb"}))
    reference = corpus[gold] if gold != "NONE" else HANDOFF_REFERENCE
    return EvalCase(
        eval_id=f"{question['id']}_{question['kind']}_{expect}",
        conversation=[Invocation(
            invocation_id=question["id"],
            user_content=types.Content(role="user", parts=[types.Part(text=q)]),
            final_response=types.Content(role="model", parts=[types.Part(text=reference)]),
            intermediate_data=IntermediateData(tool_uses=uses, tool_responses=responses),
        )],
    )


def build():
    corpus = _load(ROOT, "support_agent", "data", "corpus.json")
    questions = _load(HERE, "source", "questions.json")
    labels = _load(HERE, "source", "answer_labels.json")["labels"]
    core, partial, counts = [], [], {"answer": 0, "handoff": 0, "either": 0}
    for question in questions:
        expect = expectation(question, labels.get(question["id"]))
        counts[expect] += 1
        (partial if expect == "either" else core).append(to_case(question, expect, corpus))
    sets = {
        "support_core": EvalSet(eval_set_id="support_core", name="客服 agent 核心題",
                                description="知識庫有答案就回答，沒有答案就轉真人。", eval_cases=core),
        "support_partial": EvalSet(eval_set_id="support_partial", name="客服 agent 部分可答題",
                                   description="文件只回答一部分的題目，只檢查有沒有查知識庫和有沒有捏造。",
                                   eval_cases=partial),
    }
    return sets, counts


def main():
    sets, counts = build()
    for name, eval_set in sets.items():
        path = os.path.join(HERE, f"{name}.evalset.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(eval_set.model_dump(mode="json", by_alias=True, exclude_none=True), f,
                      ensure_ascii=False, indent=1)
            f.write("\n")
        print(f"{os.path.relpath(path, ROOT)}：{len(eval_set.eval_cases)} 題")
    print("期望行為：", counts)


if __name__ == "__main__":
    main()
