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

## support_partial：時間與 token

| 題目 | 耗時（秒） | 模型呼叫次數 | 輸入 token | 輸出 token | 其中思考 token |
|---|---|---|---|---|---|
| d05_synonym_either | 39.0 | 4 | 4302 | 156 | 0 |
| d08_colloquial_either | 12.1 | 2 | 1936 | 47 | 0 |
| d12_negative_either | 22.3 | 4 | 4066 | 150 | 0 |
| h16_synonym_either | 19.5 | 2 | 1981 | 49 | 0 |
| h17_synonym_either | 36.0 | 3 | 3087 | 138 | 0 |
| h20_colloquial_either | 17.9 | 2 | 1930 | 43 | 0 |

| 整批 | 數值 |
|---|---|
| 題數 | 6 |
| 每題平均耗時（含排隊） | 24.5 秒 |
| 模型呼叫次數 | 17 |
| 輸入 token | 17302 |
| 輸出 token（含思考） | 583 |
| 其中思考 token | 0 |
| 整批實際花費 | 46 秒 |
| 整批輸出速度 | 12.7 token/秒 |
