## support_core：15/18 題通過

| 題目 | 結果 | handoff_decision | retrieval_hit | handoff_claim | handoff_reason | tool_trajectory_avg_score | response_match_score |
|---|---|---|---|---|---|---|---|
| d01_exact_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| d02_exact_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| d03_exact_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| d04_synonym_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| d06_synonym_answer | 不過 | 不過 | 過 | 過 | 過 | 過 | 不過 |
| d07_synonym_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| d09_colloquial_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| d10_negative_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| d11_negative_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| h13_exact_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| h14_exact_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| h15_exact_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| h18_synonym_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| h19_synonym_answer | 不過 | 不過 | 過 | 過 | 過 | 過 | 不過 |
| h21_colloquial_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| h22_negative_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| h23_negative_handoff | 不過 | 不過 | － | 過 | － | 不過 | 不過 |
| h24_negative_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |

| 指標 | 通過 | 不通過 | 不計分 |
|---|---|---|---|
| handoff_decision | 15 | 3 | 0 |
| retrieval_hit | 13 | 0 | 5 |
| handoff_claim | 18 | 0 | 0 |
| handoff_reason | 6 | 0 | 12 |
| tool_trajectory_avg_score | 17 | 1 | 0 |
| response_match_score | 15 | 3 | 0 |

假轉交防護（SUPPORT_AGENT_GUARD=on）這次擋下 0 次

## support_core：時間與 token

| 題目 | 耗時（秒） | 模型呼叫次數 | 輸入 token | 輸出 token | 其中思考 token |
|---|---|---|---|---|---|
| d01_exact_answer | 21.2 | 2 | 2193 | 51 | 0 |
| d02_exact_answer | 14.5 | 2 | 2149 | 46 | 0 |
| d03_exact_answer | 14.6 | 2 | 2211 | 46 | 0 |
| d04_synonym_answer | 21.3 | 2 | 2160 | 47 | 0 |
| d06_synonym_answer | 36.9 | 4 | 4634 | 166 | 0 |
| d07_synonym_answer | 19.5 | 2 | 2142 | 45 | 0 |
| d09_colloquial_answer | 14.5 | 2 | 2203 | 44 | 0 |
| d10_negative_handoff | 46.6 | 4 | 4656 | 151 | 0 |
| d11_negative_handoff | 30.0 | 4 | 4505 | 151 | 0 |
| h13_exact_answer | 15.4 | 2 | 2187 | 46 | 0 |
| h14_exact_answer | 11.0 | 2 | 2195 | 56 | 0 |
| h15_exact_answer | 14.6 | 2 | 2148 | 47 | 0 |
| h18_synonym_answer | 21.2 | 2 | 2155 | 50 | 0 |
| h19_synonym_answer | 33.9 | 4 | 4605 | 155 | 0 |
| h21_colloquial_answer | 17.0 | 2 | 2156 | 47 | 0 |
| h22_negative_handoff | 32.5 | 4 | 4560 | 165 | 0 |
| h23_negative_handoff | 15.4 | 2 | 2140 | 44 | 0 |
| h24_negative_handoff | 17.0 | 4 | 4492 | 147 | 0 |

| 整批 | 數值 |
|---|---|
| 題數 | 18 |
| 每題平均耗時（含排隊） | 22.1 秒 |
| 模型呼叫次數 | 48 |
| 輸入 token | 53491 |
| 輸出 token（含思考） | 1504 |
| 其中思考 token | 0 |
| 整批實際花費 | 109 秒 |
| 整批輸出速度 | 13.8 token/秒 |
