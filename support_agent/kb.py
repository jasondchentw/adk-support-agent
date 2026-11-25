"""知識庫檢索：BM25 + 中文兩字切段（bigram）。

斷詞和停用詞搬自 agentic-rag-eval-lab 的 p11/retrievers.py（tok_bigram）。
BM25 的公式和 rank_bm25 的 BM25Okapi 相同，這裡用純 Python 重寫，
部署到 Cloud Run 時就不需要 numpy 或其他套件。

為什麼第一階段用 BM25 而不是語意搜尋：lab 裡語意搜尋用的是本機 Ollama 的 bge-m3，
Cloud Run 上沒有 Ollama。第二階段可以換成 Vertex AI 的向量模型，介面不用改（search 回傳的格式一樣）。
"""
import json
import math
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "data", "corpus.json"), encoding="utf-8") as f:
    CORPUS = json.load(f)
IDS = list(CORPUS)

ZH_STOP = set("的 了 嗎 呢 吧 啊 我 你 您 他 她 我們 你們 我的 你的 是 有 在 會 要 把 被 跟 和 與 或 也 都 就 還 "
              "可以 能 沒有 有沒有 不 怎麼 如何 什麼 哪裡 哪個 多久 多快 多少 請問 請 這 那 這個 那個 一個 個 "
              "然後 因為 所以 的話 到 從 為 並 後 前 內".split())
CJK = "一-鿿"


def tokenize(text):
    """英數字照舊；連續的中文字每兩個字切一段（退款須在 → 退款、款須、須在）"""
    out = []
    for run in re.findall(rf"[a-z0-9]+|[{CJK}]+", text.lower()):
        if run[0].isascii() or len(run) == 1:
            out.append(run)
        else:
            out += [run[i:i + 2] for i in range(len(run) - 1)]
    return [t for t in out if t not in ZH_STOP]


class BM25:
    """和 rank_bm25.BM25Okapi 同一條公式（k1=1.5, b=0.75, epsilon=0.25）"""

    def __init__(self, docs, k1=1.5, b=0.75, epsilon=0.25):
        self.k1, self.b = k1, b
        self.freqs = []
        df = {}
        for doc in docs:
            freq = {}
            for t in doc:
                freq[t] = freq.get(t, 0) + 1
            self.freqs.append(freq)
            for t in freq:
                df[t] = df.get(t, 0) + 1
        self.lens = [len(d) for d in docs]
        self.avgdl = sum(self.lens) / len(docs)
        n = len(docs)
        self.idf = {t: math.log(n - c + 0.5) - math.log(c + 0.5) for t, c in df.items()}
        floor = epsilon * (sum(self.idf.values()) / len(self.idf))
        for t, v in self.idf.items():           # 太常見的詞 idf 會是負的，改成一個小的正數
            if v < 0:
                self.idf[t] = floor

    def scores(self, query):
        out = []
        for freq, dl in zip(self.freqs, self.lens):
            s = 0.0
            for t in query:
                f = freq.get(t, 0)
                if f:
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
            out.append(s)
        return out


_INDEX = BM25([tokenize(CORPUS[i]) for i in IDS])


def search(query, k=3):
    """回傳最多 k 筆 [(doc_id, 分數)]，分數由高到低。完全沒有共同的詞就不算命中，回傳空的。"""
    q = tokenize(query)
    if not q:
        return []
    ranked = sorted(zip(_INDEX.scores(q), IDS), key=lambda x: (-x[0], x[1]))
    return [(doc_id, s) for s, doc_id in ranked if s > 0][:k]
