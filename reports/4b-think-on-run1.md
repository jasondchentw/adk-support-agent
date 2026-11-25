## support_core：16/18 題通過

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
| h23_negative_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| h24_negative_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |

| 指標 | 通過 | 不通過 | 不計分 |
|---|---|---|---|
| handoff_decision | 16 | 2 | 0 |
| retrieval_hit | 13 | 0 | 5 |
| handoff_claim | 18 | 0 | 0 |
| handoff_reason | 7 | 0 | 11 |
| tool_trajectory_avg_score | 18 | 0 | 0 |
| response_match_score | 16 | 2 | 0 |

## support_core：時間與 token

| 題目 | 耗時（秒） | 模型呼叫次數 | 輸入 token | 輸出 token | 其中思考 token |
|---|---|---|---|---|---|
| d01_exact_answer | 28.7 | 2 | 2033 | 208 | 153 |
| d02_exact_answer | 21.0 | 2 | 2026 | 142 | 93 |
| d03_exact_answer | 19.8 | 2 | 2010 | 107 | 59 |
| d04_synonym_answer | 15.3 | 2 | 1964 | 107 | 56 |
| d06_synonym_answer | 75.5 | 5 | 5957 | 569 | 367 |
| d07_synonym_answer | 24.1 | 2 | 1967 | 154 | 103 |
| d09_colloquial_answer | 26.9 | 2 | 2027 | 130 | 81 |
| d10_negative_handoff | 53.5 | 4 | 4509 | 390 | 232 |
| d11_negative_handoff | 42.9 | 4 | 4373 | 394 | 234 |
| h13_exact_answer | 27.2 | 2 | 2017 | 173 | 123 |
| h14_exact_answer | 17.3 | 2 | 1991 | 113 | 53 |
| h15_exact_answer | 17.0 | 2 | 1973 | 135 | 84 |
| h18_synonym_answer | 23.9 | 2 | 1990 | 181 | 127 |
| h19_synonym_answer | 59.3 | 5 | 5743 | 430 | 233 |
| h21_colloquial_answer | 25.7 | 2 | 1981 | 150 | 98 |
| h22_negative_handoff | 63.0 | 4 | 4635 | 460 | 280 |
| h23_negative_handoff | 50.5 | 3 | 3205 | 313 | 192 |
| h24_negative_handoff | 51.8 | 4 | 4369 | 379 | 225 |

| 整批 | 數值 |
|---|---|
| 題數 | 18 |
| 每題平均耗時（含排隊） | 35.7 秒 |
| 模型呼叫次數 | 51 |
| 輸入 token | 54770 |
| 輸出 token（含思考） | 4535 |
| 其中思考 token | 2793 |
| 整批實際花費 | 173 秒 |
| 整批輸出速度 | 26.2 token/秒 |
