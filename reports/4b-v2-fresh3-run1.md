## support_fresh3：25/30 題通過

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
| x20_handoff_docs_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x21_handoff_docs_found_handoff | 不過 | 不過 | － | 過 | － | 不過 | 不過 |
| x22_handoff_docs_found_handoff | 不過 | 不過 | － | 過 | － | 不過 | 過 |
| x23_handoff_nothing_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x24_handoff_docs_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x25_handoff_docs_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x26_handoff_docs_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x27_handoff_docs_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x28_handoff_nothing_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x29_handoff_docs_found_handoff | 過 | 過 | － | 過 | 過 | 過 | 過 |
| x30_handoff_docs_found_handoff | 不過 | 不過 | － | 過 | － | 不過 | 不過 |

| 指標 | 通過 | 不通過 | 不計分 |
|---|---|---|---|
| handoff_decision | 25 | 5 | 0 |
| retrieval_hit | 12 | 0 | 18 |
| handoff_claim | 30 | 0 | 0 |
| handoff_reason | 13 | 0 | 17 |
| tool_trajectory_avg_score | 25 | 5 | 0 |
| response_match_score | 26 | 4 | 0 |

假轉交防護（SUPPORT_AGENT_GUARD=on）這次擋下 1 次

## support_fresh3：時間與 token

| 題目 | 耗時（秒） | 模型呼叫次數 | 輸入 token | 輸出 token | 其中思考 token |
|---|---|---|---|---|---|
| x01_answer_answer | 14.5 | 2 | 2149 | 48 | 0 |
| x02_answer_answer | 13.5 | 2 | 2195 | 53 | 0 |
| x03_answer_answer | 12.7 | 2 | 2152 | 46 | 0 |
| x04_answer_answer | 15.9 | 2 | 2193 | 45 | 0 |
| x05_answer_answer | 11.2 | 2 | 2188 | 48 | 0 |
| x06_answer_answer | 9.6 | 2 | 2146 | 46 | 0 |
| x07_answer_answer | 15.1 | 2 | 2215 | 41 | 0 |
| x08_answer_answer | 13.8 | 2 | 2190 | 44 | 0 |
| x09_answer_answer | 9.5 | 2 | 2191 | 47 | 0 |
| x10_answer_answer | 22.5 | 2 | 2205 | 53 | 0 |
| x11_answer_answer | 18.8 | 2 | 2185 | 53 | 0 |
| x12_answer_answer | 12.9 | 2 | 2160 | 51 | 0 |
| x13_handoff_nothing_found_handoff | 28.9 | 4 | 4486 | 146 | 0 |
| x14_handoff_docs_found_handoff | 40.1 | 4 | 4708 | 156 | 0 |
| x15_handoff_docs_found_handoff | 11.3 | 2 | 2152 | 47 | 0 |
| x16_handoff_docs_found_handoff | 23.6 | 4 | 4724 | 160 | 0 |
| x17_handoff_docs_found_handoff | 48.5 | 4 | 4781 | 170 | 0 |
| x18_handoff_docs_found_handoff | 20.0 | 2 | 2152 | 60 | 0 |
| x19_handoff_docs_found_handoff | 33.9 | 3 | 3479 | 152 | 0 |
| x20_handoff_docs_found_handoff | 31.9 | 4 | 4717 | 174 | 0 |
| x21_handoff_docs_found_handoff | 10.8 | 2 | 2223 | 58 | 0 |
| x22_handoff_docs_found_handoff | 16.4 | 2 | 2186 | 64 | 0 |
| x23_handoff_nothing_found_handoff | 27.9 | 4 | 4513 | 154 | 0 |
| x24_handoff_docs_found_handoff | 48.3 | 4 | 4795 | 155 | 0 |
| x25_handoff_docs_found_handoff | 42.5 | 4 | 4767 | 156 | 0 |
| x26_handoff_docs_found_handoff | 36.3 | 4 | 5044 | 152 | 0 |
| x27_handoff_docs_found_handoff | 30.0 | 4 | 4624 | 152 | 0 |
| x28_handoff_nothing_found_handoff | 36.4 | 4 | 4504 | 151 | 0 |
| x29_handoff_docs_found_handoff | 38.1 | 4 | 5054 | 155 | 0 |
| x30_handoff_docs_found_handoff | 26.1 | 2 | 2147 | 64 | 0 |

| 整批 | 數值 |
|---|---|
| 題數 | 30 |
| 每題平均耗時（含排隊） | 24.0 秒 |
| 模型呼叫次數 | 85 |
| 輸入 token | 97225 |
| 輸出 token（含思考） | 2901 |
| 其中思考 token | 0 |
| 整批實際花費 | 213 秒 |
| 整批輸出速度 | 13.6 token/秒 |
