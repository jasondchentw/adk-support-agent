import pytest

from support_agent import kb


def test_tokenize_bigram_and_ascii():
    assert kb.tokenize("退款須在") == ["退款", "款須", "須在"]
    assert kb.tokenize("API 每分鐘 60 次") == ["api", "每分", "分鐘", "60", "次"]


def test_tokenize_drops_stopwords():
    assert "可以" not in kb.tokenize("可以刷卡嗎")


def test_exact_question_finds_its_document():
    assert kb.search("密碼重設連結多久失效")[0][0] == "password"
    assert kb.search("API 每分鐘請求次數上限")[0][0] == "ratelimit"


def test_no_shared_terms_returns_nothing():
    assert kb.search("有寄送到日本嗎") == []
    assert kb.search("Do you sell gift cards?") == []
    assert kb.search("") == []


def test_returns_at_most_k_sorted():
    hits = kb.search("訂單", k=2)
    assert len(hits) == 2 and hits[0][1] >= hits[1][1]


def test_scores_match_rank_bm25():
    """純 Python 的 BM25 要和 lab 用的 rank_bm25 算出一樣的分數"""
    rank_bm25 = pytest.importorskip("rank_bm25")
    reference = rank_bm25.BM25Okapi([kb.tokenize(kb.CORPUS[i]) for i in kb.IDS])
    for query in ["取消訂單", "密碼重設連結多久失效", "未拆封商品更換", "可以分期付款嗎"]:
        tokens = kb.tokenize(query)
        assert kb._INDEX.scores(tokens) == pytest.approx(list(reference.get_scores(tokens)))
