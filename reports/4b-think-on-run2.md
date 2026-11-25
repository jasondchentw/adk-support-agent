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
| d01_exact_answer | 27.3 | 2 | 2033 | 208 | 153 |
| d02_exact_answer | 14.6 | 2 | 2026 | 144 | 95 |
| d03_exact_answer | 16.0 | 2 | 2010 | 107 | 59 |
| d04_synonym_answer | 17.8 | 2 | 1964 | 107 | 56 |
| d06_synonym_answer | 70.5 | 5 | 5893 | 513 | 311 |
| d07_synonym_answer | 17.6 | 2 | 1967 | 154 | 103 |
| d09_colloquial_answer | 26.1 | 2 | 2027 | 130 | 81 |
| d10_negative_handoff | 44.4 | 4 | 4509 | 390 | 232 |
| d11_negative_handoff | 48.1 | 4 | 4381 | 393 | 233 |
| h13_exact_answer | 24.5 | 2 | 2017 | 173 | 123 |
| h14_exact_answer | 19.9 | 2 | 1991 | 113 | 53 |
| h15_exact_answer | 21.7 | 2 | 1973 | 135 | 84 |
| h18_synonym_answer | 21.8 | 2 | 1990 | 181 | 127 |
| h19_synonym_answer | 62.6 | 5 | 5743 | 430 | 233 |
| h21_colloquial_answer | 21.4 | 2 | 1979 | 148 | 96 |
| h22_negative_handoff | 67.2 | 4 | 4776 | 488 | 308 |
| h23_negative_handoff | 40.6 | 3 | 3201 | 321 | 200 |
| h24_negative_handoff | 51.5 | 4 | 4369 | 379 | 225 |

| 整批 | 數值 |
|---|---|
| 題數 | 18 |
| 每題平均耗時（含排隊） | 34.1 秒 |
| 模型呼叫次數 | 51 |
| 輸入 token | 54849 |
| 輸出 token（含思考） | 4514 |
| 其中思考 token | 2772 |
| 整批實際花費 | 169 秒 |
| 整批輸出速度 | 26.7 token/秒 |
