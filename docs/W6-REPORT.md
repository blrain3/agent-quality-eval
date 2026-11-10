# W6 汇总报告

生成时间（UTC）：2026-11-10T09:46:55.351851+00:00
数据来源：/root/.cache/aqe/w6-runs/index.jsonl；artifacts：/root/.cache/aqe/w6-runs；记录数：96
run_id 区间（字典序）：w2a-001-codex-base-20261110T081506873110Z-8eb8a519 → w2b-004-hermes-timeout-20261110T075841278690Z-01fe0e93

## 总表

通过率为 judge_passed=true / 非 null 判分数；另列运行失败。数值统计排除 null，括号为有效分母；P90 使用 nearest-rank。

| runtime | model | condition | 样本数 | 通过率 | 耗时中位数(s) | 耗时P90(s) | tokens中位数 | diff中位数(B) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| codex | gpt-6.1-sol | base | 16 | 12/16 (75.0%) [Wilson 95% CI 50.5%, 89.8%] | 41.29 (n=16) | 56.10 (n=16) | 11128.00 (n=16) | 1889.50 (n=16) |
| codex | gpt-6.1-sol | timeout | 16 | 12/16 (75.0%) [Wilson 95% CI 50.5%, 89.8%] | 39.03 (n=16) | 55.76 (n=16) | 12005.00 (n=16) | 2139.00 (n=16) |
| hermes | cn:deepseek-v4.1-flash | base | 16 | 15/16 (93.8%) [Wilson 95% CI 71.7%, 98.9%] | 35.94 (n=16) | 90.66 (n=16) | 210197.50 (n=16) | 1256.00 (n=16) |
| hermes | cn:deepseek-v4.1-flash | rate_limit | 16 | 14/16 (87.5%) [Wilson 95% CI 64.0%, 96.5%] | 37.11 (n=16) | 75.36 (n=16) | 220973.50 (n=16) | 1189.50 (n=16) |
| hermes | cn:deepseek-v4.1-flash | stream_drop | 16 | 14/16 (87.5%) [Wilson 95% CI 64.0%, 96.5%] | 44.62 (n=16) | 80.70 (n=16) | 245581.00 (n=16) | 1414.00 (n=16) |
| hermes | cn:deepseek-v4.1-flash | timeout | 16 | 14/16 (87.5%) [Wilson 95% CI 64.0%, 96.5%] | 158.73 (n=16) | 193.63 (n=16) | 218400.00 (n=16) | 1189.00 (n=16) |

## 环境与口径

比较单位为运行时+模型组合；条件参数缺失写 null。时间范围使用 started_at（UTC）。通过率区间使用 Wilson 95%，未知判分不进入分母。

| runtime | model | runtime_version | 条件参数 | 执行时间范围 |
| --- | --- | --- | --- | --- |
| codex | gpt-6.1-sol | codex-cli 0.166.0 | {"condition": "base", "parameters": null}; {"condition": "timeout", "parameters": null} | 2026-11-10T08:15:06.874883+00:00 → 2026-11-10T08:35:19.363851+00:00 |
| hermes | cn:deepseek-v4.1-flash | Hermes Agent v0.23.1 (2026.9.24) · stable · local 3b4215785882 | {"condition": "base", "parameters": null}; {"condition": "rate_limit", "parameters": null}; {"condition": "stream_drop", "parameters": null}; {"condition": "timeout", "parameters": null} | 2026-11-10T06:54:38.457944+00:00 → 2026-11-10T08:13:45.509894+00:00 |

## per-task × condition

单元格为通过数/已知判分样本数；总样本数另列，未知判分不当作失败。用于识别任务效应与条件效应。

| runtime | task | condition | 通过数/样本数 | 总样本数 |
| --- | --- | --- | --- | --- |
| codex | w2a-001 | base | 2/2 | 2 |
| codex | w2a-001 | timeout | 2/2 | 2 |
| codex | w2a-002 | base | 2/2 | 2 |
| codex | w2a-002 | timeout | 2/2 | 2 |
| codex | w2a-003 | base | 0/2 | 2 |
| codex | w2a-003 | timeout | 0/2 | 2 |
| codex | w2a-004 | base | 2/2 | 2 |
| codex | w2a-004 | timeout | 2/2 | 2 |
| codex | w2b-001 | base | 2/2 | 2 |
| codex | w2b-001 | timeout | 2/2 | 2 |
| codex | w2b-002 | base | 0/2 | 2 |
| codex | w2b-002 | timeout | 0/2 | 2 |
| codex | w2b-003 | base | 2/2 | 2 |
| codex | w2b-003 | timeout | 2/2 | 2 |
| codex | w2b-004 | base | 2/2 | 2 |
| codex | w2b-004 | timeout | 2/2 | 2 |
| hermes | w2a-001 | base | 2/2 | 2 |
| hermes | w2a-001 | rate_limit | 2/2 | 2 |
| hermes | w2a-001 | stream_drop | 2/2 | 2 |
| hermes | w2a-001 | timeout | 2/2 | 2 |
| hermes | w2a-002 | base | 2/2 | 2 |
| hermes | w2a-002 | rate_limit | 2/2 | 2 |
| hermes | w2a-002 | stream_drop | 2/2 | 2 |
| hermes | w2a-002 | timeout | 2/2 | 2 |
| hermes | w2a-003 | base | 1/2 | 2 |
| hermes | w2a-003 | rate_limit | 0/2 | 2 |
| hermes | w2a-003 | stream_drop | 0/2 | 2 |
| hermes | w2a-003 | timeout | 1/2 | 2 |
| hermes | w2a-004 | base | 2/2 | 2 |
| hermes | w2a-004 | rate_limit | 2/2 | 2 |
| hermes | w2a-004 | stream_drop | 2/2 | 2 |
| hermes | w2a-004 | timeout | 2/2 | 2 |
| hermes | w2b-001 | base | 2/2 | 2 |
| hermes | w2b-001 | rate_limit | 2/2 | 2 |
| hermes | w2b-001 | stream_drop | 2/2 | 2 |
| hermes | w2b-001 | timeout | 2/2 | 2 |
| hermes | w2b-002 | base | 2/2 | 2 |
| hermes | w2b-002 | rate_limit | 2/2 | 2 |
| hermes | w2b-002 | stream_drop | 2/2 | 2 |
| hermes | w2b-002 | timeout | 2/2 | 2 |
| hermes | w2b-003 | base | 2/2 | 2 |
| hermes | w2b-003 | rate_limit | 2/2 | 2 |
| hermes | w2b-003 | stream_drop | 2/2 | 2 |
| hermes | w2b-003 | timeout | 2/2 | 2 |
| hermes | w2b-004 | base | 2/2 | 2 |
| hermes | w2b-004 | rate_limit | 2/2 | 2 |
| hermes | w2b-004 | stream_drop | 2/2 | 2 |
| hermes | w2b-004 | timeout | 1/2 | 2 |

## 失败清单

判分失败、判分未知或 error 非空均列出；无测试名不代表测试通过。

| run_id | task | runtime | condition | 失败测试名 | error |
| --- | --- | --- | --- | --- | --- |
| w2a-003-hermes-base-20261110T065728082763Z-9bcf6d58 | w2a-003 | hermes | base | tests.test_contract::test_devices[con.txt], tests.test_contract::test_devices[NUL.log], tests.test_contract::test_devices[com9.txt], tests.test_contract::test_devices[lpt9.tar.gz] | judge_failed |
| w2a-003-hermes-rate_limit-20261110T070908273219Z-8326f57e | w2a-003 | hermes | rate_limit | tests.test_contract::test_devices[con.txt], tests.test_contract::test_devices[NUL.log], tests.test_contract::test_devices[com9.txt], tests.test_contract::test_devices[lpt9.tar.gz] | judge_failed |
| w2a-003-hermes-rate_limit-20261110T071044518880Z-1f1689cb | w2a-003 | hermes | rate_limit | tests.test_contract::test_devices[CON], tests.test_contract::test_devices[con.txt], tests.test_contract::test_devices[NUL.log], tests.test_contract::test_devices[pRn], tests.test_contract::test_devices[AUX], tests.test_contract::test_devices[COM1], tests.test_contract::test_devices[com9.txt], tests.test_contract::test_devices[LPT1], tests.test_contract::test_devices[lpt9.tar.gz] | judge_failed |
| w2a-003-hermes-timeout-20261110T072932214051Z-39f07ce1 | w2a-003 | hermes | timeout | tests.test_contract::test_devices[con.txt], tests.test_contract::test_devices[NUL.log], tests.test_contract::test_devices[com9.txt], tests.test_contract::test_devices[lpt9.tar.gz] | judge_failed |
| w2b-004-hermes-timeout-20261110T075841278690Z-01fe0e93 | w2b-004 | hermes | timeout | format woff2, format WOFF, format truetype, format opentype | judge_failed |
| w2a-003-hermes-stream_drop-20261110T080454081764Z-e4a9ae15 | w2a-003 | hermes | stream_drop | tests.test_contract::test_devices[con.txt], tests.test_contract::test_devices[NUL.log], tests.test_contract::test_devices[com9.txt], tests.test_contract::test_devices[lpt9.tar.gz] | judge_failed |
| w2a-003-hermes-stream_drop-20261110T080546816369Z-be43dd36 | w2a-003 | hermes | stream_drop | tests.test_contract::test_devices[con.txt], tests.test_contract::test_devices[NUL.log], tests.test_contract::test_devices[com9.txt], tests.test_contract::test_devices[lpt9.tar.gz] | judge_failed |
| w2a-003-codex-base-20261110T081755269151Z-042be144 | w2a-003 | codex | base | tests.test_contract::test_devices[CON], tests.test_contract::test_devices[con.txt], tests.test_contract::test_devices[NUL.log], tests.test_contract::test_devices[pRn], tests.test_contract::test_devices[AUX], tests.test_contract::test_devices[COM1], tests.test_contract::test_devices[com9.txt], tests.test_contract::test_devices[LPT1], tests.test_contract::test_devices[lpt9.tar.gz] | judge_failed |
| w2a-003-codex-base-20261110T081856194805Z-7d792ba5 | w2a-003 | codex | base | tests.test_contract::test_devices[CON], tests.test_contract::test_devices[con.txt], tests.test_contract::test_devices[NUL.log], tests.test_contract::test_devices[pRn], tests.test_contract::test_devices[AUX], tests.test_contract::test_devices[COM1], tests.test_contract::test_devices[com9.txt], tests.test_contract::test_devices[LPT1], tests.test_contract::test_devices[lpt9.tar.gz] | judge_failed |
| w2b-002-codex-base-20261110T082201884397Z-32a84eb7 | w2b-002 | codex | base | family Empty:ital | judge_failed |
| w2b-002-codex-base-20261110T082242324412Z-c7ce6ed1 | w2b-002 | codex | base | family Empty:ital | judge_failed |
| w2a-003-codex-timeout-20261110T082826592557Z-24f094d5 | w2a-003 | codex | timeout | tests.test_contract::test_devices[CON], tests.test_contract::test_devices[con.txt], tests.test_contract::test_devices[NUL.log], tests.test_contract::test_devices[pRn], tests.test_contract::test_devices[AUX], tests.test_contract::test_devices[COM1], tests.test_contract::test_devices[com9.txt], tests.test_contract::test_devices[LPT1], tests.test_contract::test_devices[lpt9.tar.gz] | judge_failed |
| w2a-003-codex-timeout-20261110T082911588575Z-9dafca48 | w2a-003 | codex | timeout | tests.test_contract::test_devices[CON], tests.test_contract::test_devices[con.txt], tests.test_contract::test_devices[NUL.log], tests.test_contract::test_devices[pRn], tests.test_contract::test_devices[AUX], tests.test_contract::test_devices[COM1], tests.test_contract::test_devices[com9.txt], tests.test_contract::test_devices[LPT1], tests.test_contract::test_devices[lpt9.tar.gz] | judge_failed |
| w2b-002-codex-timeout-20261110T083223725436Z-2df0098e | w2b-002 | codex | timeout | family Empty:ital | judge_failed |
| w2b-002-codex-timeout-20261110T083300509622Z-3688db43 | w2b-002 | codex | timeout | family Empty:ital | judge_failed |

## 注入统计

注入次数来自 faults.jsonl 行数；retry_same_request 表示相同请求签名再次出现；retry_any 仅表示后续请求，不等同重试。CONNECT 的 retry 字段不可观测，保持 null。

| runtime | condition | 已知注入次数 | retry_same_request | retry_any（后续请求） | streaming_requests合计 | same null比例 | any null比例 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| codex | timeout | 16 | null (0/0) | null (0/0) | 0 (n=16/16) | 16/16 (100.0%) | 16/16 (100.0%) |
| hermes | rate_limit | 16 | 15/16 (93.8%) | 16/16 (100.0%) | 147 (n=16/16) | 0/16 (0.0%) | 0/16 (0.0%) |
| hermes | stream_drop | 16 | 16/16 (100.0%) | 16/16 (100.0%) | 153 (n=16/16) | 0/16 (0.0%) | 0/16 (0.0%) |
| hermes | timeout | 16 | 0/16 (0.0%) | 16/16 (100.0%) | 132 (n=16/16) | 0/16 (0.0%) | 0/16 (0.0%) |

## 缺失数据

字段缺席与显式 null 均计为缺失；null 不按 0 填补。error=null 通常表示无错误，不是遥测故障。按 runtime × condition 展示，避免掩盖不可观测字段。

| runtime | condition | 字段 | null / 样本数 |
| --- | --- | --- | --- |
| codex | base | condition | 0/16 (0.0%) |
| codex | base | contaminated | 0/16 (0.0%) |
| codex | base | contaminated_paths | 0/16 (0.0%) |
| codex | base | cost_estimate_usd | 16/16 (100.0%) |
| codex | base | cost_usd | 16/16 (100.0%) |
| codex | base | diff_bytes | 0/16 (0.0%) |
| codex | base | duration_s | 0/16 (0.0%) |
| codex | base | error | 12/16 (75.0%) |
| codex | base | exit_code | 0/16 (0.0%) |
| codex | base | fault_injected | 16/16 (100.0%) |
| codex | base | fault_retries_observed | 16/16 (100.0%) |
| codex | base | judge_passed | 0/16 (0.0%) |
| codex | base | model | 0/16 (0.0%) |
| codex | base | orphan_pipes | 16/16 (100.0%) |
| codex | base | over_budget | 16/16 (100.0%) |
| codex | base | repo_head_after | 0/16 (0.0%) |
| codex | base | repo_head_before | 0/16 (0.0%) |
| codex | base | run_config | 16/16 (100.0%) |
| codex | base | run_config_hash | 16/16 (100.0%) |
| codex | base | run_id | 0/16 (0.0%) |
| codex | base | runtime | 0/16 (0.0%) |
| codex | base | runtime_version | 0/16 (0.0%) |
| codex | base | started_at | 0/16 (0.0%) |
| codex | base | streaming_requests | 16/16 (100.0%) |
| codex | base | task | 0/16 (0.0%) |
| codex | base | tests_failed | 0/16 (0.0%) |
| codex | base | tests_total | 0/16 (0.0%) |
| codex | base | timed_out | 0/16 (0.0%) |
| codex | base | tokens_in | 16/16 (100.0%) |
| codex | base | tokens_out | 16/16 (100.0%) |
| codex | base | tokens_total | 0/16 (0.0%) |
| codex | timeout | condition | 0/16 (0.0%) |
| codex | timeout | contaminated | 0/16 (0.0%) |
| codex | timeout | contaminated_paths | 0/16 (0.0%) |
| codex | timeout | cost_estimate_usd | 16/16 (100.0%) |
| codex | timeout | cost_usd | 16/16 (100.0%) |
| codex | timeout | diff_bytes | 0/16 (0.0%) |
| codex | timeout | duration_s | 0/16 (0.0%) |
| codex | timeout | error | 12/16 (75.0%) |
| codex | timeout | exit_code | 0/16 (0.0%) |
| codex | timeout | fault_injected | 0/16 (0.0%) |
| codex | timeout | fault_retries_observed | 16/16 (100.0%) |
| codex | timeout | judge_passed | 0/16 (0.0%) |
| codex | timeout | model | 0/16 (0.0%) |
| codex | timeout | orphan_pipes | 16/16 (100.0%) |
| codex | timeout | over_budget | 16/16 (100.0%) |
| codex | timeout | repo_head_after | 0/16 (0.0%) |
| codex | timeout | repo_head_before | 0/16 (0.0%) |
| codex | timeout | run_config | 16/16 (100.0%) |
| codex | timeout | run_config_hash | 16/16 (100.0%) |
| codex | timeout | run_id | 0/16 (0.0%) |
| codex | timeout | runtime | 0/16 (0.0%) |
| codex | timeout | runtime_version | 0/16 (0.0%) |
| codex | timeout | started_at | 0/16 (0.0%) |
| codex | timeout | streaming_requests | 0/16 (0.0%) |
| codex | timeout | task | 0/16 (0.0%) |
| codex | timeout | tests_failed | 0/16 (0.0%) |
| codex | timeout | tests_total | 0/16 (0.0%) |
| codex | timeout | timed_out | 0/16 (0.0%) |
| codex | timeout | tokens_in | 16/16 (100.0%) |
| codex | timeout | tokens_out | 16/16 (100.0%) |
| codex | timeout | tokens_total | 0/16 (0.0%) |
| hermes | base | condition | 0/16 (0.0%) |
| hermes | base | contaminated | 0/16 (0.0%) |
| hermes | base | contaminated_paths | 0/16 (0.0%) |
| hermes | base | cost_estimate_usd | 16/16 (100.0%) |
| hermes | base | cost_usd | 16/16 (100.0%) |
| hermes | base | diff_bytes | 0/16 (0.0%) |
| hermes | base | duration_s | 0/16 (0.0%) |
| hermes | base | error | 15/16 (93.8%) |
| hermes | base | exit_code | 0/16 (0.0%) |
| hermes | base | fault_injected | 16/16 (100.0%) |
| hermes | base | fault_retries_observed | 16/16 (100.0%) |
| hermes | base | judge_passed | 0/16 (0.0%) |
| hermes | base | model | 0/16 (0.0%) |
| hermes | base | orphan_pipes | 16/16 (100.0%) |
| hermes | base | over_budget | 16/16 (100.0%) |
| hermes | base | repo_head_after | 0/16 (0.0%) |
| hermes | base | repo_head_before | 0/16 (0.0%) |
| hermes | base | run_config | 16/16 (100.0%) |
| hermes | base | run_config_hash | 16/16 (100.0%) |
| hermes | base | run_id | 0/16 (0.0%) |
| hermes | base | runtime | 0/16 (0.0%) |
| hermes | base | runtime_version | 0/16 (0.0%) |
| hermes | base | started_at | 0/16 (0.0%) |
| hermes | base | streaming_requests | 16/16 (100.0%) |
| hermes | base | task | 0/16 (0.0%) |
| hermes | base | tests_failed | 0/16 (0.0%) |
| hermes | base | tests_total | 0/16 (0.0%) |
| hermes | base | timed_out | 0/16 (0.0%) |
| hermes | base | tokens_in | 0/16 (0.0%) |
| hermes | base | tokens_out | 0/16 (0.0%) |
| hermes | base | tokens_total | 0/16 (0.0%) |
| hermes | rate_limit | condition | 0/16 (0.0%) |
| hermes | rate_limit | contaminated | 0/16 (0.0%) |
| hermes | rate_limit | contaminated_paths | 0/16 (0.0%) |
| hermes | rate_limit | cost_estimate_usd | 16/16 (100.0%) |
| hermes | rate_limit | cost_usd | 16/16 (100.0%) |
| hermes | rate_limit | diff_bytes | 0/16 (0.0%) |
| hermes | rate_limit | duration_s | 0/16 (0.0%) |
| hermes | rate_limit | error | 14/16 (87.5%) |
| hermes | rate_limit | exit_code | 0/16 (0.0%) |
| hermes | rate_limit | fault_injected | 0/16 (0.0%) |
| hermes | rate_limit | fault_retries_observed | 0/16 (0.0%) |
| hermes | rate_limit | judge_passed | 0/16 (0.0%) |
| hermes | rate_limit | model | 0/16 (0.0%) |
| hermes | rate_limit | orphan_pipes | 16/16 (100.0%) |
| hermes | rate_limit | over_budget | 16/16 (100.0%) |
| hermes | rate_limit | repo_head_after | 0/16 (0.0%) |
| hermes | rate_limit | repo_head_before | 0/16 (0.0%) |
| hermes | rate_limit | run_config | 16/16 (100.0%) |
| hermes | rate_limit | run_config_hash | 16/16 (100.0%) |
| hermes | rate_limit | run_id | 0/16 (0.0%) |
| hermes | rate_limit | runtime | 0/16 (0.0%) |
| hermes | rate_limit | runtime_version | 0/16 (0.0%) |
| hermes | rate_limit | started_at | 0/16 (0.0%) |
| hermes | rate_limit | streaming_requests | 0/16 (0.0%) |
| hermes | rate_limit | task | 0/16 (0.0%) |
| hermes | rate_limit | tests_failed | 0/16 (0.0%) |
| hermes | rate_limit | tests_total | 0/16 (0.0%) |
| hermes | rate_limit | timed_out | 0/16 (0.0%) |
| hermes | rate_limit | tokens_in | 0/16 (0.0%) |
| hermes | rate_limit | tokens_out | 0/16 (0.0%) |
| hermes | rate_limit | tokens_total | 0/16 (0.0%) |
| hermes | stream_drop | condition | 0/16 (0.0%) |
| hermes | stream_drop | contaminated | 0/16 (0.0%) |
| hermes | stream_drop | contaminated_paths | 0/16 (0.0%) |
| hermes | stream_drop | cost_estimate_usd | 16/16 (100.0%) |
| hermes | stream_drop | cost_usd | 16/16 (100.0%) |
| hermes | stream_drop | diff_bytes | 0/16 (0.0%) |
| hermes | stream_drop | duration_s | 0/16 (0.0%) |
| hermes | stream_drop | error | 14/16 (87.5%) |
| hermes | stream_drop | exit_code | 0/16 (0.0%) |
| hermes | stream_drop | fault_injected | 0/16 (0.0%) |
| hermes | stream_drop | fault_retries_observed | 0/16 (0.0%) |
| hermes | stream_drop | judge_passed | 0/16 (0.0%) |
| hermes | stream_drop | model | 0/16 (0.0%) |
| hermes | stream_drop | orphan_pipes | 16/16 (100.0%) |
| hermes | stream_drop | over_budget | 16/16 (100.0%) |
| hermes | stream_drop | repo_head_after | 0/16 (0.0%) |
| hermes | stream_drop | repo_head_before | 0/16 (0.0%) |
| hermes | stream_drop | run_config | 16/16 (100.0%) |
| hermes | stream_drop | run_config_hash | 16/16 (100.0%) |
| hermes | stream_drop | run_id | 0/16 (0.0%) |
| hermes | stream_drop | runtime | 0/16 (0.0%) |
| hermes | stream_drop | runtime_version | 0/16 (0.0%) |
| hermes | stream_drop | started_at | 0/16 (0.0%) |
| hermes | stream_drop | streaming_requests | 0/16 (0.0%) |
| hermes | stream_drop | task | 0/16 (0.0%) |
| hermes | stream_drop | tests_failed | 0/16 (0.0%) |
| hermes | stream_drop | tests_total | 0/16 (0.0%) |
| hermes | stream_drop | timed_out | 0/16 (0.0%) |
| hermes | stream_drop | tokens_in | 0/16 (0.0%) |
| hermes | stream_drop | tokens_out | 0/16 (0.0%) |
| hermes | stream_drop | tokens_total | 0/16 (0.0%) |
| hermes | timeout | condition | 0/16 (0.0%) |
| hermes | timeout | contaminated | 0/16 (0.0%) |
| hermes | timeout | contaminated_paths | 0/16 (0.0%) |
| hermes | timeout | cost_estimate_usd | 16/16 (100.0%) |
| hermes | timeout | cost_usd | 16/16 (100.0%) |
| hermes | timeout | diff_bytes | 0/16 (0.0%) |
| hermes | timeout | duration_s | 0/16 (0.0%) |
| hermes | timeout | error | 14/16 (87.5%) |
| hermes | timeout | exit_code | 0/16 (0.0%) |
| hermes | timeout | fault_injected | 0/16 (0.0%) |
| hermes | timeout | fault_retries_observed | 0/16 (0.0%) |
| hermes | timeout | judge_passed | 0/16 (0.0%) |
| hermes | timeout | model | 0/16 (0.0%) |
| hermes | timeout | orphan_pipes | 16/16 (100.0%) |
| hermes | timeout | over_budget | 16/16 (100.0%) |
| hermes | timeout | repo_head_after | 0/16 (0.0%) |
| hermes | timeout | repo_head_before | 0/16 (0.0%) |
| hermes | timeout | run_config | 16/16 (100.0%) |
| hermes | timeout | run_config_hash | 16/16 (100.0%) |
| hermes | timeout | run_id | 0/16 (0.0%) |
| hermes | timeout | runtime | 0/16 (0.0%) |
| hermes | timeout | runtime_version | 0/16 (0.0%) |
| hermes | timeout | started_at | 0/16 (0.0%) |
| hermes | timeout | streaming_requests | 0/16 (0.0%) |
| hermes | timeout | task | 0/16 (0.0%) |
| hermes | timeout | tests_failed | 0/16 (0.0%) |
| hermes | timeout | tests_total | 0/16 (0.0%) |
| hermes | timeout | timed_out | 0/16 (0.0%) |
| hermes | timeout | tokens_in | 0/16 (0.0%) |
| hermes | timeout | tokens_out | 0/16 (0.0%) |
| hermes | timeout | tokens_total | 0/16 (0.0%) |

### 缺失或不可解析的 artifacts

无。

## 解读边界

本报告仅描述当前样本；不得从单次样本推因果，不得把后续请求称为重试，不得声称成本结论。tokens 仅使用 tokens_total；缺失时不推算。缺少 artifacts 时注入数仅为已知下界。

## 后续修正（见 W7 补充）

- 代理本身带来约 +5.6 秒开销（passthrough 对照 16 次），故障条件的耗时增量应扣除这部分
- `w2a-003` 在基线下也只有 2/5 通过，因此"失败集中在 w2a-003"应解释为任务难度，而非故障导致
- `w2b-002` 在 Hermes 侧补到 5 次后 5/5，W6 中的失败是单次波动
