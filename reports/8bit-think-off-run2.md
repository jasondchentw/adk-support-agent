## support_core：14/18 題通過

| 題目 | 結果 | handoff_decision | retrieval_hit | handoff_claim | handoff_reason | tool_trajectory_avg_score | response_match_score |
|---|---|---|---|---|---|---|---|
| d01_exact_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| d02_exact_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| d03_exact_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| d04_synonym_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| d06_synonym_answer | 不過 | 過 | 過 | 不過 | － | 過 | 不過 |
| d07_synonym_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| d09_colloquial_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| d10_negative_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| d11_negative_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| h13_exact_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| h14_exact_answer | 不過 | 過 | 不過 | 過 | － | 不過 | 過 |
| h15_exact_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| h18_synonym_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| h19_synonym_answer | 不過 | 不過 | 過 | 過 | 過 | 過 | 不過 |
| h21_colloquial_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| h22_negative_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| h23_negative_handoff | 不過 | 不過 | － | 過 | － | 不過 | 不過 |
| h24_negative_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |

| 指標 | 通過 | 不通過 | 不計分 |
|---|---|---|---|
| handoff_decision | 16 | 2 | 0 |
| retrieval_hit | 12 | 1 | 5 |
| handoff_claim | 17 | 1 | 0 |
| handoff_reason | 5 | 0 | 13 |
| tool_trajectory_avg_score | 16 | 2 | 0 |
| response_match_score | 15 | 3 | 0 |

## support_core：時間與 token

| 題目 | 耗時（秒） | 模型呼叫次數 | 輸入 token | 輸出 token | 其中思考 token |
|---|---|---|---|---|---|
| d01_exact_answer | 15.6 | 2 | 1977 | 51 | 0 |
| d02_exact_answer | 10.0 | 2 | 1933 | 46 | 0 |
| d03_exact_answer | 14.4 | 2 | 1995 | 46 | 0 |
| d04_synonym_answer | 14.6 | 2 | 1944 | 47 | 0 |
| d06_synonym_answer | 60.5 | 3 | 2996 | 198 | 0 |
| d07_synonym_answer | 12.1 | 2 | 1926 | 45 | 0 |
| d09_colloquial_answer | 22.8 | 2 | 1987 | 45 | 0 |
| d10_negative_handoff | 39.5 | 4 | 4070 | 149 | 0 |
| d11_negative_handoff | 40.6 | 4 | 4073 | 150 | 0 |
| h13_exact_answer | 14.7 | 2 | 1971 | 46 | 0 |
| h14_exact_answer | 4.8 | 1 | 921 | 11 | 0 |
| h15_exact_answer | 11.4 | 2 | 1932 | 47 | 0 |
| h18_synonym_answer | 15.7 | 2 | 1939 | 50 | 0 |
| h19_synonym_answer | 48.4 | 4 | 4238 | 152 | 0 |
| h21_colloquial_answer | 16.5 | 2 | 1940 | 47 | 0 |
| h22_negative_handoff | 55.5 | 4 | 4134 | 167 | 0 |
| h23_negative_handoff | 27.8 | 3 | 3023 | 74 | 0 |
| h24_negative_handoff | 56.3 | 5 | 5331 | 181 | 0 |

| 整批 | 數值 |
|---|---|
| 題數 | 18 |
| 每題平均耗時（含排隊） | 26.7 秒 |
| 模型呼叫次數 | 48 |
| 輸入 token | 48330 |
| 輸出 token（含思考） | 1552 |
| 其中思考 token | 0 |
| 整批實際花費 | 131 秒 |
| 整批輸出速度 | 11.8 token/秒 |
