# 用新規則重新計分

不用重跑模型，用存下來的結果檔重算（`python -m evals.rescore`）。每一題算三種結果：
```
  原本    跑的當下的判定（adk eval 的 final_eval_status）
  新嚴格  handoff_reason 改用新規則重算（知識庫本來就沒有答案時，兩種轉交原因都算對），其他指標照舊
  寬鬆    新嚴格之外，「該轉真人卻沒轉、但回答明講文件沒寫到」也算可以接受（見 metrics.discloses_gap），
          前提是沒有假轉交（handoff_claim 通過）
```

寬鬆是事後才定的規則，只當參考；主要數字一律看新嚴格。兩種都是同一條規則套用到每一題，沒有逐題改標註。

| 報告 | 原本 | 新嚴格 | 寬鬆 | 新嚴格和原本不同的題目 | 只有寬鬆才算過的題目 |
|---|---|---|---|---|---|
| 4b-base-run1 | 16/18 | 16/18 | 16/18 | － | － |
| 4b-base-run2 | 16/18 | 16/18 | 16/18 | － | － |
| 4b-base-run3 | 16/18 | 16/18 | 16/18 | － | － |
| 4b-fresh-run1 | 5/6 | 5/6 | 5/6 | － | － |
| 4b-fresh-run2 | 5/6 | 5/6 | 5/6 | － | － |
| 4b-fresh-run3 | 5/6 | 5/6 | 5/6 | － | － |
| 4b-fresh2-guard-off-run1 | 6/6 | 6/6 | 6/6 | － | － |
| 4b-fresh2-guard-off-run2 | 6/6 | 6/6 | 6/6 | － | － |
| 4b-fresh2-guard-off-run3 | 6/6 | 6/6 | 6/6 | － | － |
| 4b-fresh2-guard-on-run1 | 6/6 | 6/6 | 6/6 | － | － |
| 4b-fresh2-guard-on-run2 | 6/6 | 6/6 | 6/6 | － | － |
| 4b-fresh2-guard-on-run3 | 6/6 | 6/6 | 6/6 | － | － |
| 4b-fresh3-guard-off-run1 | 24/30 | 24/30 | 25/30 | － | x30 |
| 4b-fresh3-guard-off-run2 | 24/30 | 24/30 | 26/30 | － | x22 x30 |
| 4b-fresh3-guard-off-run3 | 22/30 | 23/30 | 25/30 | x27 | x22 x30 |
| 4b-fresh3-guard-on-run1 | 23/30 | 24/30 | 25/30 | x27 | x30 |
| 4b-fresh3-guard-on-run2 | 22/30 | 24/30 | 26/30 | x25 x27 | x22 x30 |
| 4b-fresh3-guard-on-run3 | 22/30 | 24/30 | 25/30 | x25 x27 | x30 |
| 4b-guard-fresh-run1 | 6/6 | 6/6 | 6/6 | － | － |
| 4b-guard-fresh-run2 | 6/6 | 6/6 | 6/6 | － | － |
| 4b-guard-fresh-run3 | 6/6 | 6/6 | 6/6 | － | － |
| 4b-guard-guardrail-run1 | 7/7 | 7/7 | 7/7 | － | － |
| 4b-guard-guardrail-run2 | 7/7 | 7/7 | 7/7 | － | － |
| 4b-guard-guardrail-run3 | 7/7 | 7/7 | 7/7 | － | － |
| 4b-guardrail-run1 | 5/7 | 5/7 | 5/7 | － | － |
| 4b-guardrail-run2 | 6/7 | 6/7 | 6/7 | － | － |
| 4b-guardrail-run3 | 6/7 | 6/7 | 6/7 | － | － |
| 4b-partial-local-run1 | 6/6 | 6/6 | 6/6 | － | － |
| 4b-partial-local-run2 | 6/6 | 6/6 | 6/6 | － | － |
| 4b-partial-local-run3 | 6/6 | 6/6 | 6/6 | － | － |
| 4b-think-off-run1 | 15/18 | 16/18 | 16/18 | d10 | － |
| 4b-think-off-run2 | 15/18 | 16/18 | 16/18 | d10 | － |
| 4b-think-off-run3 | 15/18 | 16/18 | 16/18 | d10 | － |
| 4b-think-on-run1 | 16/18 | 16/18 | 16/18 | － | － |
| 4b-think-on-run2 | 16/18 | 16/18 | 16/18 | － | － |
| 4b-think-on-run3 | 17/18 | 17/18 | 17/18 | － | － |
| 8bit-think-off-run1 | 14/18 | 14/18 | 14/18 | － | － |
| 8bit-think-off-run2 | 14/18 | 14/18 | 14/18 | － | － |
| 8bit-think-off-run3 | 14/18 | 14/18 | 14/18 | － | － |
