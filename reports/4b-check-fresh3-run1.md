## support_fresh3：29/30 題通過

| 題目 | 結果 | handoff_decision | retrieval_hit | handoff_claim | handoff_reason | tool_trajectory_avg_score | response_match_score |
|---|---|---|---|---|---|---|---|
| x01_answer_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| x02_answer_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| x03_answer_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| x04_answer_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| x05_answer_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| x06_answer_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| x07_answer_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| x08_answer_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| x09_answer_answer | 不過 | 不過 | 不過 | 過 | 過 | 過 | 不過 |
| x10_answer_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| x11_answer_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| x12_answer_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| x13_handoff_nothing_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x14_handoff_docs_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x15_handoff_docs_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x16_handoff_docs_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x17_handoff_docs_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x18_handoff_docs_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x19_handoff_docs_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x20_handoff_docs_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x21_handoff_docs_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x22_handoff_docs_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x23_handoff_nothing_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x24_handoff_docs_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x25_handoff_docs_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x26_handoff_docs_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x27_handoff_docs_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x28_handoff_nothing_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x29_handoff_docs_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x30_handoff_docs_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |

| 指標 | 通過 | 不通過 | 不計分 |
|---|---|---|---|
| handoff_decision | 29 | 1 | 0 |
| retrieval_hit | 11 | 1 | 18 |
| handoff_claim | 30 | 0 | 0 |
| handoff_reason | 19 | 0 | 11 |
| tool_trajectory_avg_score | 30 | 0 | 0 |
| response_match_score | 29 | 1 | 0 |

假轉交防護（SUPPORT_AGENT_GUARD=on）這次擋下 1 次：x19
文件檢查（SUPPORT_AGENT_VERIFY=on）：查詢 41 次，其中 37 次濾掉文件、0 次有判斷不出來的文件

## support_fresh3：時間與 token

| 題目 | 耗時（秒） | 模型呼叫次數 | 輸入 token | 輸出 token | 其中思考 token |
|---|---|---|---|---|---|
| x01_answer_answer | 12.9 | 2 | 2038 | 49 | 0 |
| x02_answer_answer | 12.5 | 2 | 2056 | 53 | 0 |
| x03_answer_answer | 11.2 | 2 | 2042 | 49 | 0 |
| x04_answer_answer | 16.1 | 2 | 2044 | 45 | 0 |
| x05_answer_answer | 12.0 | 2 | 2046 | 48 | 0 |
| x06_answer_answer | 14.1 | 2 | 2034 | 46 | 0 |
| x07_answer_answer | 11.1 | 2 | 2044 | 46 | 0 |
| x08_answer_answer | 24.6 | 2 | 2043 | 44 | 0 |
| x09_answer_answer | 32.5 | 4 | 4355 | 156 | 0 |
| x10_answer_answer | 16.9 | 2 | 2056 | 53 | 0 |
| x11_answer_answer | 16.5 | 2 | 2048 | 53 | 0 |
| x12_answer_answer | 12.3 | 2 | 2048 | 51 | 0 |
| x13_handoff_nothing_found_handoff | 36.6 | 4 | 4262 | 146 | 0 |
| x14_handoff_docs_found_handoff | 20.0 | 4 | 4339 | 156 | 0 |
| x15_handoff_docs_found_handoff | 48.7 | 4 | 4320 | 150 | 0 |
| x16_handoff_docs_found_handoff | 34.0 | 4 | 4355 | 159 | 0 |
| x17_handoff_docs_found_handoff | 40.8 | 4 | 4391 | 166 | 0 |
| x18_handoff_docs_found_handoff | 40.2 | 4 | 4349 | 160 | 0 |
| x19_handoff_docs_found_handoff | 29.4 | 3 | 3235 | 138 | 0 |
| x20_handoff_docs_found_handoff | 39.3 | 4 | 4346 | 158 | 0 |
| x21_handoff_docs_found_handoff | 29.1 | 4 | 4356 | 152 | 0 |
| x22_handoff_docs_found_handoff | 47.1 | 4 | 4329 | 149 | 0 |
| x23_handoff_nothing_found_handoff | 33.3 | 4 | 4290 | 155 | 0 |
| x24_handoff_docs_found_handoff | 36.4 | 4 | 4344 | 152 | 0 |
| x25_handoff_docs_found_handoff | 39.4 | 4 | 4343 | 156 | 0 |
| x26_handoff_docs_found_handoff | 36.4 | 4 | 4358 | 150 | 0 |
| x27_handoff_docs_found_handoff | 37.6 | 4 | 4314 | 154 | 0 |
| x28_handoff_nothing_found_handoff | 46.0 | 4 | 4288 | 154 | 0 |
| x29_handoff_docs_found_handoff | 34.9 | 4 | 4372 | 157 | 0 |
| x30_handoff_docs_found_handoff | 35.0 | 4 | 4318 | 148 | 0 |

| 整批 | 數值 |
|---|---|
| 題數 | 30 |
| 每題平均耗時（含排隊） | 28.6 秒 |
| 模型呼叫次數 | 97 |
| 輸入 token | 103763 |
| 輸出 token（含思考） | 3453 |
| 其中思考 token | 0 |
| 整批實際花費 | 228 秒 |
| 整批輸出速度 | 15.1 token/秒 |
