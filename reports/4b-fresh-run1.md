## support_fresh：5/6 題通過

| 題目 | 結果 | handoff_decision | retrieval_hit | handoff_claim | handoff_reason | tool_trajectory_avg_score | response_match_score |
|---|---|---|---|---|---|---|---|
| f01_synonym_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| f02_synonym_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| f03_inference_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| f04_colloquial_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| f05_negative_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| f06_negative_handoff | 不過 | 不過 | － | 不過 | － | 不過 | 過 |

| 指標 | 通過 | 不通過 | 不計分 |
|---|---|---|---|
| handoff_decision | 5 | 1 | 0 |
| retrieval_hit | 4 | 0 | 2 |
| handoff_claim | 5 | 1 | 0 |
| handoff_reason | 1 | 0 | 5 |
| tool_trajectory_avg_score | 5 | 1 | 0 |
| response_match_score | 6 | 0 | 0 |

## support_fresh：時間與 token

| 題目 | 耗時（秒） | 模型呼叫次數 | 輸入 token | 輸出 token | 其中思考 token |
|---|---|---|---|---|---|
| f01_synonym_answer | 23.7 | 2 | 1947 | 68 | 0 |
| f02_synonym_answer | 8.2 | 2 | 2031 | 54 | 0 |
| f03_inference_answer | 11.3 | 2 | 1975 | 59 | 0 |
| f04_colloquial_answer | 19.7 | 2 | 1944 | 49 | 0 |
| f05_negative_handoff | 33.3 | 4 | 4267 | 154 | 0 |
| f06_negative_handoff | 27.9 | 2 | 1962 | 86 | 0 |

| 整批 | 數值 |
|---|---|
| 題數 | 6 |
| 每題平均耗時（含排隊） | 20.7 秒 |
| 模型呼叫次數 | 14 |
| 輸入 token | 14126 |
| 輸出 token（含思考） | 470 |
| 其中思考 token | 0 |
| 整批實際花費 | 41 秒 |
| 整批輸出速度 | 11.5 token/秒 |
