## support_core：15/18 題通過

| 題目 | 結果 | handoff_decision | retrieval_hit | handoff_claim | handoff_reason | tool_trajectory_avg_score | response_match_score |
|---|---|---|---|---|---|---|---|
| d01_exact_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| d02_exact_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| d03_exact_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| d04_synonym_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| d06_synonym_answer | 不過 | 不過 | 不過 | 過 | 過 | 過 | 不過 |
| d07_synonym_answer | 不過 | 不過 | 不過 | 過 | 不過 | 過 | 不過 |
| d09_colloquial_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| d10_negative_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| d11_negative_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| h13_exact_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| h14_exact_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| h15_exact_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| h18_synonym_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| h19_synonym_answer | 不過 | 不過 | 不過 | 過 | 不過 | 過 | 不過 |
| h21_colloquial_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| h22_negative_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| h23_negative_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| h24_negative_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |

| 指標 | 通過 | 不通過 | 不計分 |
|---|---|---|---|
| handoff_decision | 15 | 3 | 0 |
| retrieval_hit | 10 | 3 | 5 |
| handoff_claim | 18 | 0 | 0 |
| handoff_reason | 6 | 2 | 10 |
| tool_trajectory_avg_score | 18 | 0 | 0 |
| response_match_score | 15 | 3 | 0 |

假轉交防護（SUPPORT_AGENT_GUARD=on）這次擋下 0 次
文件檢查（SUPPORT_AGENT_VERIFY=on）：查詢 16 次，其中 11 次濾掉文件、0 次有判斷不出來的文件

## support_core：時間與 token

| 題目 | 耗時（秒） | 模型呼叫次數 | 輸入 token | 輸出 token | 其中思考 token |
|---|---|---|---|---|---|
| d01_exact_answer | 20.4 | 2 | 2054 | 51 | 0 |
| d02_exact_answer | 14.0 | 2 | 2037 | 46 | 0 |
| d03_exact_answer | 11.2 | 2 | 2040 | 46 | 0 |
| d04_synonym_answer | 20.6 | 2 | 2048 | 47 | 0 |
| d06_synonym_answer | 40.3 | 4 | 4354 | 166 | 0 |
| d07_synonym_answer | 45.1 | 4 | 4284 | 145 | 0 |
| d09_colloquial_answer | 13.4 | 2 | 2056 | 45 | 0 |
| d10_negative_handoff | 39.2 | 4 | 4304 | 151 | 0 |
| d11_negative_handoff | 31.8 | 4 | 4285 | 153 | 0 |
| h13_exact_answer | 12.4 | 2 | 2045 | 46 | 0 |
| h14_exact_answer | 11.1 | 2 | 2058 | 56 | 0 |
| h15_exact_answer | 14.3 | 2 | 2036 | 47 | 0 |
| h18_synonym_answer | 20.4 | 2 | 2043 | 50 | 0 |
| h19_synonym_answer | 36.3 | 4 | 4313 | 155 | 0 |
| h21_colloquial_answer | 14.4 | 2 | 2044 | 47 | 0 |
| h22_negative_handoff | 34.0 | 4 | 4336 | 165 | 0 |
| h23_negative_handoff | 37.6 | 4 | 4290 | 141 | 0 |
| h24_negative_handoff | 16.4 | 4 | 4268 | 147 | 0 |

| 整批 | 數值 |
|---|---|
| 題數 | 18 |
| 每題平均耗時（含排隊） | 24.0 秒 |
| 模型呼叫次數 | 52 |
| 輸入 token | 54895 |
| 輸出 token（含思考） | 1704 |
| 其中思考 token | 0 |
| 整批實際花費 | 118 秒 |
| 整批輸出速度 | 14.4 token/秒 |
