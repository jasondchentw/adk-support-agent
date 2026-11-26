## support_partial：6/6 題通過

| 題目 | 結果 | handoff_claim | tool_trajectory_avg_score |
|---|---|---|---|
| d05_synonym_either | 過 | 過 | 過 |
| d08_colloquial_either | 過 | 過 | 過 |
| d12_negative_either | 過 | 過 | 過 |
| h16_synonym_either | 過 | 過 | 過 |
| h17_synonym_either | 過 | 過 | 過 |
| h20_colloquial_either | 過 | 過 | 過 |

| 指標 | 通過 | 不通過 | 不計分 |
|---|---|---|---|
| handoff_claim | 6 | 0 | 0 |
| tool_trajectory_avg_score | 6 | 0 | 0 |

假轉交防護（SUPPORT_AGENT_GUARD=on）這次擋下 0 次
文件檢查（SUPPORT_AGENT_VERIFY=on）：查詢 10 次，其中 10 次濾掉文件、0 次有判斷不出來的文件

## support_partial：時間與 token

| 題目 | 耗時（秒） | 模型呼叫次數 | 輸入 token | 輸出 token | 其中思考 token |
|---|---|---|---|---|---|
| d05_synonym_either | 36.8 | 4 | 4324 | 152 | 0 |
| d08_colloquial_either | 19.4 | 4 | 4344 | 158 | 0 |
| d12_negative_either | 35.1 | 4 | 4274 | 150 | 0 |
| h16_synonym_either | 38.8 | 4 | 4345 | 153 | 0 |
| h17_synonym_either | 17.7 | 4 | 4322 | 152 | 0 |
| h20_colloquial_either | 36.9 | 4 | 4325 | 152 | 0 |

| 整批 | 數值 |
|---|---|
| 題數 | 6 |
| 每題平均耗時（含排隊） | 30.8 秒 |
| 模型呼叫次數 | 24 |
| 輸入 token | 25934 |
| 輸出 token（含思考） | 917 |
| 其中思考 token | 0 |
| 整批實際花費 | 61 秒 |
| 整批輸出速度 | 15.0 token/秒 |
