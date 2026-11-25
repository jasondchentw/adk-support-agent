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
| d10_negative_handoff | 不過 | 過 | － | 過 | 不過 | 過 | 過 |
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
| handoff_reason | 6 | 1 | 11 |
| tool_trajectory_avg_score | 18 | 0 | 0 |
| response_match_score | 16 | 2 | 0 |

## support_core：時間與 token

| 題目 | 耗時（秒） | 模型呼叫次數 | 輸入 token | 輸出 token | 其中思考 token |
|---|---|---|---|---|---|
| d01_exact_answer | 17.0 | 2 | 1977 | 51 | 0 |
| d02_exact_answer | 7.2 | 2 | 1933 | 46 | 0 |
| d03_exact_answer | 14.7 | 2 | 1995 | 46 | 0 |
| d04_synonym_answer | 10.4 | 2 | 1944 | 47 | 0 |
| d06_synonym_answer | 41.7 | 4 | 4204 | 167 | 0 |
| d07_synonym_answer | 15.0 | 2 | 1926 | 45 | 0 |
| d09_colloquial_answer | 17.6 | 2 | 1987 | 44 | 0 |
| d10_negative_handoff | 34.5 | 4 | 4224 | 151 | 0 |
| d11_negative_handoff | 32.8 | 4 | 4073 | 151 | 0 |
| h13_exact_answer | 18.9 | 2 | 1971 | 46 | 0 |
| h14_exact_answer | 14.5 | 2 | 1979 | 56 | 0 |
| h15_exact_answer | 11.1 | 2 | 1932 | 47 | 0 |
| h18_synonym_answer | 15.7 | 2 | 1939 | 50 | 0 |
| h19_synonym_answer | 39.9 | 4 | 4173 | 156 | 0 |
| h21_colloquial_answer | 14.2 | 2 | 1940 | 47 | 0 |
| h22_negative_handoff | 41.5 | 4 | 4128 | 165 | 0 |
| h23_negative_handoff | 30.6 | 4 | 4232 | 142 | 0 |
| h24_negative_handoff | 39.8 | 4 | 4060 | 147 | 0 |

| 整批 | 數值 |
|---|---|
| 題數 | 18 |
| 每題平均耗時（含排隊） | 23.2 秒 |
| 模型呼叫次數 | 50 |
| 輸入 token | 50617 |
| 輸出 token（含思考） | 1604 |
| 其中思考 token | 0 |
| 整批實際花費 | 114 秒 |
| 整批輸出速度 | 14.1 token/秒 |
