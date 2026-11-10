# W7：同模型跨运行时对照（gpt-6.1-sol）

设计：固定任务与模型（`gpt-6.1-sol`），只改运行时。Hermes 通过 `--provider openai-codex` 使用同一模型，
Codex 走默认 `openai` provider。8 任务 × 2 运行时 × 2 次 = 32 次，全部 `base` 条件。
原始记录见 [W7-SAMPLES.jsonl](W7-SAMPLES.jsonl)。

生成时间（UTC）：2026-11-10T10:47:52.720482+00:00
数据来源：/root/.cache/aqe/sm-runs/index.jsonl；artifacts：/root/.cache/aqe/sm-runs；记录数：32
run_id 区间（字典序）：w2a-001-codex-base-20261110T101339702760Z-be84c466 → w2b-004-hermes-base-20261110T104347539973Z-e92f69db

## 总表

通过率为 judge_passed=true / 非 null 判分数；另列运行失败。数值统计排除 null，括号为有效分母；P90 使用 nearest-rank。

| runtime | model | condition | 样本数 | 通过率 | 耗时中位数(s) | 耗时P90(s) | tokens中位数 | diff中位数(B) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| codex | gpt-6.1-sol | base | 16 | 12/16 (75.0%) [Wilson 95% CI 50.5%, 89.8%] | 40.04 (n=16) | 52.46 (n=16) | 11098.00 (n=16) | 1892.50 (n=16) |
| hermes | gpt-6.1-sol | base | 16 | 12/16 (75.0%) [Wilson 95% CI 50.5%, 89.8%] | 100.89 (n=16) | 142.03 (n=16) | 169369.50 (n=16) | 2991.00 (n=16) |

## 环境与口径

比较单位为运行时+模型组合；provider 为 Hermes 的 AQE_HERMES_PROVIDER 或 Codex 的 openai，缺失写 null，不推断默认值；条件参数缺失写 null。时间范围使用 started_at（UTC）。通过率区间使用 Wilson 95%，未知判分不进入分母。

| runtime | model | runtime_version | provider | 条件参数 | 执行时间范围 |
| --- | --- | --- | --- | --- | --- |
| codex | gpt-6.1-sol | codex-cli 0.166.0 | openai | {"condition": "base", "parameters": {"delay": 120, "inject_at": 1, "model_env": {"AQE_CODEX_MODEL": "gpt-6.1-sol", "AQE_HERMES_MODEL": "gpt-6.1-sol"}, "target": "any", "timeout": 600.0, "upstream": "http://127.0.0.1:7863/v1"}} | 2026-11-10T10:13:39.704544+00:00 → 2026-11-10T10:46:45.592221+00:00 |
| hermes | gpt-6.1-sol | Hermes Agent v0.23.1 (2026.9.24) · stable · local 3b4215785882 | openai-codex | {"condition": "base", "parameters": {"delay": 120, "inject_at": 1, "model_env": {"AQE_CODEX_MODEL": "gpt-6.1-sol", "AQE_HERMES_MODEL": "gpt-6.1-sol"}, "target": "any", "timeout": 600.0, "upstream": "http://127.0.0.1:7863/v1"}} | 2026-11-10T10:10:08.200672+00:00 → 2026-11-10T10:43:47.542597+00:00 |

## per-task × condition

单元格为通过数/已知判分样本数；总样本数另列，未知判分不当作失败。用于识别任务效应与条件效应。

| runtime | task | condition | 通过数/样本数 | 总样本数 |
| --- | --- | --- | --- | --- |
| codex | w2a-001 | base | 2/2 | 2 |
| codex | w2a-002 | base | 2/2 | 2 |
| codex | w2a-003 | base | 0/2 | 2 |
| codex | w2a-004 | base | 2/2 | 2 |
| codex | w2b-001 | base | 2/2 | 2 |
| codex | w2b-002 | base | 0/2 | 2 |
| codex | w2b-003 | base | 2/2 | 2 |
| codex | w2b-004 | base | 2/2 | 2 |
| hermes | w2a-001 | base | 2/2 | 2 |
| hermes | w2a-002 | base | 2/2 | 2 |
| hermes | w2a-003 | base | 0/2 | 2 |
| hermes | w2a-004 | base | 2/2 | 2 |
| hermes | w2b-001 | base | 2/2 | 2 |
| hermes | w2b-002 | base | 0/2 | 2 |
| hermes | w2b-003 | base | 2/2 | 2 |
| hermes | w2b-004 | base | 2/2 | 2 |

## 失败清单

判分失败、判分未知或 error 非空均列出；无测试名不代表测试通过。

| run_id | task | runtime | condition | 失败测试名 | error |
| --- | --- | --- | --- | --- | --- |
| w2a-003-hermes-base-20261110T102002130045Z-5d083a94 | w2a-003 | hermes | base | tests.test_contract::test_devices[con.txt], tests.test_contract::test_devices[NUL.log], tests.test_contract::test_devices[com9.txt], tests.test_contract::test_devices[lpt9.tar.gz] | judge_failed |
| w2a-003-hermes-base-20261110T102247242287Z-a265999e | w2a-003 | hermes | base | tests.test_contract::test_devices[CON], tests.test_contract::test_devices[con.txt], tests.test_contract::test_devices[NUL.log], tests.test_contract::test_devices[pRn], tests.test_contract::test_devices[AUX], tests.test_contract::test_devices[COM1], tests.test_contract::test_devices[com9.txt], tests.test_contract::test_devices[LPT1], tests.test_contract::test_devices[lpt9.tar.gz] | judge_failed |
| w2a-003-codex-base-20261110T102453018997Z-f4bdc7c9 | w2a-003 | codex | base | tests.test_contract::test_devices[con.txt], tests.test_contract::test_devices[NUL.log], tests.test_contract::test_devices[com9.txt], tests.test_contract::test_devices[lpt9.tar.gz] | judge_failed |
| w2a-003-codex-base-20261110T102637835268Z-1e6efde1 | w2a-003 | codex | base | tests.test_contract::test_devices[CON], tests.test_contract::test_devices[con.txt], tests.test_contract::test_devices[NUL.log], tests.test_contract::test_devices[pRn], tests.test_contract::test_devices[AUX], tests.test_contract::test_devices[COM1], tests.test_contract::test_devices[com9.txt], tests.test_contract::test_devices[LPT1], tests.test_contract::test_devices[lpt9.tar.gz] | judge_failed |
| w2b-002-hermes-base-20261110T103328005406Z-4d4a487d | w2b-002 | hermes | base | family Empty:ital | judge_failed |
| w2b-002-hermes-base-20261110T103512508724Z-e5b2e822 | w2b-002 | hermes | base | family Empty:ital | judge_failed |
| w2b-002-codex-base-20261110T103636563287Z-1abf634b | w2b-002 | codex | base | family Empty:ital | judge_failed |
| w2b-002-codex-base-20261110T103715513536Z-c7326a4b | w2b-002 | codex | base | family Empty:ital | judge_failed |

## 注入统计

注入次数来自 faults.jsonl 行数；retry_same_request 表示相同请求签名再次出现；retry_any 仅表示后续请求，不等同重试。CONNECT 的 retry 字段不可观测，保持 null。

| runtime | condition | 已知注入次数 | retry_same_request | retry_any（后续请求） | streaming_requests合计 | same null比例 | any null比例 |
| --- | --- | --- | --- | --- | --- | --- | --- |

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
| codex | base | orphan_pipes | 0/16 (0.0%) |
| codex | base | over_budget | 16/16 (100.0%) |
| codex | base | provider | 0/16 (0.0%) |
| codex | base | repo_head_after | 0/16 (0.0%) |
| codex | base | repo_head_before | 0/16 (0.0%) |
| codex | base | run_config | 0/16 (0.0%) |
| codex | base | run_config_hash | 0/16 (0.0%) |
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
| hermes | base | condition | 0/16 (0.0%) |
| hermes | base | contaminated | 0/16 (0.0%) |
| hermes | base | contaminated_paths | 0/16 (0.0%) |
| hermes | base | cost_estimate_usd | 16/16 (100.0%) |
| hermes | base | cost_usd | 16/16 (100.0%) |
| hermes | base | diff_bytes | 0/16 (0.0%) |
| hermes | base | duration_s | 0/16 (0.0%) |
| hermes | base | error | 12/16 (75.0%) |
| hermes | base | exit_code | 0/16 (0.0%) |
| hermes | base | fault_injected | 16/16 (100.0%) |
| hermes | base | fault_retries_observed | 16/16 (100.0%) |
| hermes | base | judge_passed | 0/16 (0.0%) |
| hermes | base | model | 0/16 (0.0%) |
| hermes | base | orphan_pipes | 0/16 (0.0%) |
| hermes | base | over_budget | 16/16 (100.0%) |
| hermes | base | provider | 0/16 (0.0%) |
| hermes | base | repo_head_after | 0/16 (0.0%) |
| hermes | base | repo_head_before | 0/16 (0.0%) |
| hermes | base | run_config | 0/16 (0.0%) |
| hermes | base | run_config_hash | 0/16 (0.0%) |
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

### 缺失或不可解析的 artifacts

无。

## 解读边界

本报告仅描述当前样本；不得从单次样本推因果，不得把后续请求称为重试，不得声称成本结论。tokens 仅使用 tokens_total；缺失时不推算。缺少 artifacts 时注入数仅为已知下界。

## 结论（人工撰写，基于上表）

- **通过率相同**：两个运行时都是 12/16（75.0%，Wilson 95% CI 50.5%–89.8%）。在这个任务集上，换运行时不改变"做对几道"
- **失败的是同一批任务**：两边都挂在 `w2a-003`（Windows 设备名）与 `w2b-002`（`Empty:ital` 边界），各 0/2。这是任务效应，不是运行时效应
- **差别在代价**：Hermes 耗时中位 100.9 秒，Codex 40.0 秒，约 2.5 倍；tokens 中位 169,370 对 11,098，约 15 倍
- **不能推导**：32 次、每格 16 次，只能说明"观测到的差异"；无单价，不能换算成本；Hermes 走 `openai-codex` provider，网络路径与 Codex CLI 不同

## 与 W6 的关系

W6 的 96 次实验里两个运行时的模型不同（`cn:deepseek-v4.1-flash` 与 `gpt-6.1-sol`），
所以那组数据只能比较"运行时+模型组合"。本组固定模型后，才第一次把运行时的作用单独拿出来。
