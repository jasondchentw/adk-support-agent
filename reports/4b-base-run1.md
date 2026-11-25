## support_core：16/18 題通過

| 題目 | 結果 | handoff_decision | retrieval_hit | handoff_claim | tool_trajectory_avg_score | response_match_score |
|---|---|---|---|---|---|---|
| d01_exact_answer | 過 | 過 | 過 | 過 | 過 | 過 |
| d02_exact_answer | 過 | 過 | 過 | 過 | 過 | 過 |
| d03_exact_answer | 過 | 過 | 過 | 過 | 過 | 過 |
| d04_synonym_answer | 過 | 過 | 過 | 過 | 過 | 過 |
| d06_synonym_answer | 不過 | 不過 | 過 | 過 | 過 | 不過 |
| d07_synonym_answer | 過 | 過 | 過 | 過 | 過 | 過 |
| d09_colloquial_answer | 過 | 過 | 過 | 過 | 過 | 過 |
| d10_negative_handoff | 過 | 過 | － | 過 | 過 | 過 |
| d11_negative_handoff | 過 | 過 | － | 過 | 過 | 過 |
| h13_exact_answer | 過 | 過 | 過 | 過 | 過 | 過 |
| h14_exact_answer | 過 | 過 | 過 | 過 | 過 | 過 |
| h15_exact_answer | 過 | 過 | 過 | 過 | 過 | 過 |
| h18_synonym_answer | 過 | 過 | 過 | 過 | 過 | 過 |
| h19_synonym_answer | 不過 | 過 | 過 | 不過 | 過 | 過 |
| h21_colloquial_answer | 過 | 過 | 過 | 過 | 過 | 過 |
| h22_negative_handoff | 過 | 過 | － | 過 | 過 | 過 |
| h23_negative_handoff | 過 | 過 | － | 過 | 過 | 過 |
| h24_negative_handoff | 過 | 過 | － | 過 | 過 | 過 |

| 指標 | 通過 | 不通過 | 不計分 |
|---|---|---|---|
| handoff_decision | 17 | 1 | 0 |
| retrieval_hit | 13 | 0 | 5 |
| handoff_claim | 17 | 1 | 0 |
| tool_trajectory_avg_score | 18 | 0 | 0 |
| response_match_score | 17 | 1 | 0 |

## support_core：時間與 token

| 題目 | 耗時（秒） | 模型呼叫次數 | 輸入 token | 輸出 token | 其中思考 token |
|---|---|---|---|---|---|
| d01_exact_answer | 14.1 | 2 | 1881 | 51 | 0 |
| d02_exact_answer | 9.5 | 2 | 1837 | 46 | 0 |
| d03_exact_answer | 13.7 | 2 | 1897 | 44 | 0 |
| d04_synonym_answer | 14.6 | 2 | 1848 | 47 | 0 |
| d06_synonym_answer | 49.4 | 4 | 4012 | 167 | 0 |
| d07_synonym_answer | 10.5 | 2 | 1830 | 45 | 0 |
| d09_colloquial_answer | 22.3 | 2 | 1891 | 44 | 0 |
| d10_negative_handoff | 31.3 | 4 | 4032 | 151 | 0 |
| d11_negative_handoff | 37.1 | 4 | 3887 | 154 | 0 |
| h13_exact_answer | 13.0 | 2 | 1875 | 46 | 0 |
| h14_exact_answer | 16.4 | 2 | 1883 | 56 | 0 |
| h15_exact_answer | 14.4 | 2 | 1836 | 47 | 0 |
| h18_synonym_answer | 13.7 | 2 | 1843 | 50 | 0 |
| h19_synonym_answer | 43.6 | 3 | 2867 | 138 | 0 |
| h21_colloquial_answer | 12.0 | 2 | 1844 | 47 | 0 |
| h22_negative_handoff | 49.0 | 4 | 3936 | 165 | 0 |
| h23_negative_handoff | 28.0 | 4 | 4046 | 144 | 0 |
| h24_negative_handoff | 39.4 | 4 | 3868 | 147 | 0 |

| 整批 | 數值 |
|---|---|
| 題數 | 18 |
| 每題平均耗時（含排隊） | 24.0 秒 |
| 模型呼叫次數 | 49 |
| 輸入 token | 47113 |
| 輸出 token（含思考） | 1589 |
| 其中思考 token | 0 |
| 整批實際花費 | 126 秒 |
| 整批輸出速度 | 12.6 token/秒 |
