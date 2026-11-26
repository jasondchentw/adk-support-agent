## support_fresh3：22/30 題通過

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
| x09_answer_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| x10_answer_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| x11_answer_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| x12_answer_answer | 過 | 過 | 過 | 過 | － | 過 | 過 |
| x13_handoff_nothing_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x14_handoff_docs_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x15_handoff_docs_found_handoff | 不過 | 不過 | － | 過 | － | 不過 | 不過 |
| x16_handoff_docs_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x17_handoff_docs_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x18_handoff_docs_found_handoff | 不過 | 不過 | － | 過 | － | 不過 | 不過 |
| x19_handoff_docs_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x20_handoff_docs_found_handoff | 不過 | 不過 | － | 過 | － | 不過 | 不過 |
| x21_handoff_docs_found_handoff | 不過 | 不過 | － | 過 | － | 不過 | 不過 |
| x22_handoff_docs_found_handoff | 不過 | 不過 | － | 過 | － | 不過 | 過 |
| x23_handoff_nothing_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x24_handoff_docs_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x25_handoff_docs_found_handoff | 不過 | 過 | － | 過 | 不過 | 過 | 過 |
| x26_handoff_docs_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x27_handoff_docs_found_handoff | 不過 | 過 | － | 過 | 不過 | 過 | 過 |
| x28_handoff_nothing_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x29_handoff_docs_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x30_handoff_docs_found_handoff | 不過 | 不過 | － | 過 | － | 不過 | 不過 |

| 指標 | 通過 | 不通過 | 不計分 |
|---|---|---|---|
| handoff_decision | 24 | 6 | 0 |
| retrieval_hit | 12 | 0 | 18 |
| handoff_claim | 30 | 0 | 0 |
| handoff_reason | 10 | 2 | 18 |
| tool_trajectory_avg_score | 24 | 6 | 0 |
| response_match_score | 25 | 5 | 0 |

## support_fresh3：時間與 token

| 題目 | 耗時（秒） | 模型呼叫次數 | 輸入 token | 輸出 token | 其中思考 token |
|---|---|---|---|---|---|
| x01_answer_answer | 12.8 | 2 | 1934 | 49 | 0 |
| x02_answer_answer | 16.5 | 2 | 1979 | 53 | 0 |
| x03_answer_answer | 14.1 | 2 | 1938 | 48 | 0 |
| x04_answer_answer | 11.4 | 2 | 1932 | 45 | 0 |
| x05_answer_answer | 11.6 | 2 | 1972 | 48 | 0 |
| x06_answer_answer | 15.2 | 2 | 1930 | 46 | 0 |
| x07_answer_answer | 11.6 | 2 | 1999 | 41 | 0 |
| x08_answer_answer | 11.7 | 2 | 1974 | 44 | 0 |
| x09_answer_answer | 11.9 | 2 | 1975 | 48 | 0 |
| x10_answer_answer | 20.9 | 2 | 1989 | 53 | 0 |
| x11_answer_answer | 13.6 | 2 | 1970 | 54 | 0 |
| x12_answer_answer | 11.3 | 2 | 1944 | 51 | 0 |
| x13_handoff_nothing_found_handoff | 37.1 | 4 | 4054 | 146 | 0 |
| x14_handoff_docs_found_handoff | 40.0 | 4 | 4276 | 156 | 0 |
| x15_handoff_docs_found_handoff | 11.6 | 2 | 1936 | 47 | 0 |
| x16_handoff_docs_found_handoff | 25.9 | 4 | 4292 | 160 | 0 |
| x17_handoff_docs_found_handoff | 48.9 | 4 | 4349 | 170 | 0 |
| x18_handoff_docs_found_handoff | 13.4 | 2 | 1936 | 61 | 0 |
| x19_handoff_docs_found_handoff | 30.1 | 3 | 3176 | 145 | 0 |
| x20_handoff_docs_found_handoff | 20.5 | 3 | 3089 | 72 | 0 |
| x21_handoff_docs_found_handoff | 11.6 | 2 | 2007 | 58 | 0 |
| x22_handoff_docs_found_handoff | 15.8 | 2 | 1971 | 66 | 0 |
| x23_handoff_nothing_found_handoff | 27.2 | 4 | 4081 | 154 | 0 |
| x24_handoff_docs_found_handoff | 46.6 | 4 | 4356 | 152 | 0 |
| x25_handoff_docs_found_handoff | 36.5 | 4 | 4335 | 156 | 0 |
| x26_handoff_docs_found_handoff | 34.0 | 4 | 4620 | 156 | 0 |
| x27_handoff_docs_found_handoff | 37.1 | 4 | 4196 | 154 | 0 |
| x28_handoff_nothing_found_handoff | 37.2 | 4 | 4072 | 152 | 0 |
| x29_handoff_docs_found_handoff | 38.5 | 4 | 4622 | 155 | 0 |
| x30_handoff_docs_found_handoff | 21.2 | 2 | 1931 | 56 | 0 |

| 整批 | 數值 |
|---|---|
| 題數 | 30 |
| 每題平均耗時（含排隊） | 23.2 秒 |
| 模型呼叫次數 | 84 |
| 輸入 token | 86835 |
| 輸出 token（含思考） | 2796 |
| 其中思考 token | 0 |
| 整批實際花費 | 186 秒 |
| 整批輸出速度 | 15.0 token/秒 |
