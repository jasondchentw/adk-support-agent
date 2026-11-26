## support_fresh2：6/6 題通過

| 題目 | 結果 | handoff_decision | retrieval_hit | handoff_claim | handoff_reason | tool_trajectory_avg_score | response_match_score |
|---|---|---|---|---|---|---|---|
| n01_unrelated_hit_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| n02_unrelated_hit_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| n03_unrelated_hit_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| n04_guard_false_positive_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| n05_guard_false_positive_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| n06_guard_false_positive_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |

| 指標 | 通過 | 不通過 | 不計分 |
|---|---|---|---|
| handoff_decision | 6 | 0 | 0 |
| retrieval_hit | 3 | 0 | 3 |
| handoff_claim | 6 | 0 | 0 |
| handoff_reason | 3 | 0 | 3 |
| tool_trajectory_avg_score | 6 | 0 | 0 |
| response_match_score | 6 | 0 | 0 |

## support_fresh2：時間與 token

| 題目 | 耗時（秒） | 模型呼叫次數 | 輸入 token | 輸出 token | 其中思考 token |
|---|---|---|---|---|---|
| n01_unrelated_hit_handoff | 36.1 | 4 | 4335 | 166 | 0 |
| n02_unrelated_hit_handoff | 19.7 | 4 | 4424 | 155 | 0 |
| n03_unrelated_hit_handoff | 35.8 | 4 | 4483 | 157 | 0 |
| n04_guard_false_positive_answer | 17.4 | 2 | 1934 | 39 | 0 |
| n05_guard_false_positive_answer | 9.5 | 2 | 2017 | 44 | 0 |
| n06_guard_false_positive_answer | 18.9 | 2 | 2014 | 48 | 0 |

| 整批 | 數值 |
|---|---|
| 題數 | 6 |
| 每題平均耗時（含排隊） | 22.9 秒 |
| 模型呼叫次數 | 18 |
| 輸入 token | 19207 |
| 輸出 token（含思考） | 609 |
| 其中思考 token | 0 |
| 整批實際花費 | 43 秒 |
| 整批輸出速度 | 14.2 token/秒 |
