# W3 运行器

从仓库根运行，使用现有 Python 环境，不需要安装依赖：

```bash
.venv/bin/python -m aqe run --task tasks/w2a-001 --runtime hermes --condition base --repeat 1
.venv/bin/python -m aqe run --task tasks/w2a-001 --runtime codex --condition base --repeat 1 --timeout 900 --budget-usd 1.0
.venv/bin/python -m pytest tests -q
```

只支持 base；repeat 必须为正整数。每次执行创建独立的
`~/.cache/aqe/runs/<task>-<runtime>-<condition>-<UTC微秒时间>-<随机后缀>/workspace/`，
可用 `AQE_RUN_ROOT` 覆盖（支持 `~` 和相对路径，解析成绝对路径）；拒绝仓库内部的 run root。
workspace 是 task workspace 的独立拷贝，也是 agent 的 cwd。prompt.md 前固定加入绝对工作目录、
只允许修改该目录及不要访问其他路径的前言，不传解答或隐藏测试。
准备时再复制一份只读 baseline/，diff.patch 始终相对该快照计算，绝不再读取任务目录作基线。
目录中另有 agent.log、judge.json、result.json、repo-before.json、repo-after.json；
索引追加到 `$AQE_RUN_ROOT/index.jsonl`（未设置时使用默认目录）。
判分调用现有 judge，使用任务自己的测试超时。运行器不修改阈值、任务或测试。

## 参数与运行时

Hermes 使用固定入口 `/root/.hermes/hermes-agent/.hermes/bin/hermes`，
先调用 --version 与 --help，再使用 `-z PROMPT --in WORKSPACE`。
help 明确支持 --usage-file 时才启用它，从 JSON 读取 input_tokens、output_tokens、
total_tokens 和 model。忽略运行时的 estimated_cost_usd（没有可核验的单价来源）。临时 usage 文件读取后删除，只保留允许的字段。
`AQE_HERMES_MODEL` 设置 --model；未设置沿用运行时当前默认，未观测到模型名时记 null。

Codex 使用 PATH 中 codex，执行
`codex exec --skip-git-repo-check --sandbox workspace-write [-m MODEL] -C WORKSPACE -`，
prompt 从 stdin 送入。`AQE_CODEX_MODEL` 可固定模型；未设置沿用当前默认，
从输出 model 行记录实际名称。从结尾 `tokens used N` 读取 tokens_total，
不能推导输入/输出拆分，所以 tokens_in、tokens_out 保持 null。
两个适配器都先调用 --version，只取输出第一行；失败或第一行为 “Up to date” 一类状态信息时记 null。

agent 执行默认超时 900 秒，超时 SIGKILL 整个进程组并收集日志；
正常结束也清理残留进程。版本探测最多 10 秒，Hermes help 最多 10 秒，
判分另受 task.yaml timeout_s 限制，所以命令总耗时可略长于 --timeout。
agent 日志合并 stdout/stderr；不读取或打印 Hermes .env，
写入日志前屏蔽环境中密钥类变量值和常见 Authorization/API key/cookie 字段。
这不是任意输出的通用秘密识别器；运行时自身在用户目录产生的日志由运行时管理。

## 预算

**预算为事后判定，不是实时中断。** 默认 --budget-usd 1.0。
优先使用实测 cost_usd，否则使用明确标记的 cost_estimate_usd。
没有可靠单价时 cost_estimate_usd=null，不以 0.0 代替未知费用，也不采纳 Hermes 自报估算。
如需要本地估算，可设置 `AQE_HERMES_INPUT_USD_PER_MILLION` 和
`AQE_HERMES_OUTPUT_USD_PER_MILLION`（Codex 前缀同理）。
只有同时获得输入/输出量和显式单价才计算。
只有总 token 数的 Codex 可设置 `AQE_CODEX_TOTAL_USD_PER_MILLION`，
这是使用者提供的混合单价假设，估算不是实际账单。
没有内置单价表；单价来源为使用者显式提供的上述环境变量，使用者应自行核验供应商费率。未提供单价不内置猜测价格；费用未知则 over_budget=null，不能视为预算内。
费用大于预算时 over_budget=true，error 含 over_budget，CLI 返回 2。
没有实时 token 流，也不修改 provider 或代理。

## JSONL 字段

缺失数据统一 null，0 只表示实际观测到零。

| 字段 | 含义 |
| --- | --- |
| run_id / task / runtime / condition | 唯一执行 ID、任务目录名、适配器、base |
| runtime_version / model | 运行时报告的版本和模型；无法观测为 null |
| started_at / duration_s | UTC ISO 时间；版本探测和 agent 执行耗时秒数，不含判分 |
| exit_code / timed_out | agent 进程退出码；是否由运行器超时杀死 |
| tokens_in / tokens_out / tokens_total | 运行时报告的用量；不会把总量填成输入或输出 |
| cost_usd / cost_estimate_usd | 实测费用 / 明确标记的估算费用（美元） |
| judge_passed / tests_total / tests_failed | 现有 judge 的结果 |
| contaminated / contaminated_paths | 仓库是否被污染 / 相对仓库的变化路径；HEAD 变化以 .git/HEAD 表示 |
| repo_head_before / repo_head_after | 运行开始前和结束后的 Git HEAD |
| diff_bytes | agent 结束、判分前生成的补丁字节数 |
| over_budget | true 超预算，false 已知费用未超，null 无法判断 |
| error | 失败分类，可用分号组合；无失败为 null |

运行前与判分结束后只读记录 `git status --porcelain=v1 -z --untracked-files=all` 和
`git rev-parse HEAD`。状态或 HEAD 不一致即污染；另外比较受控文件内容哈希、权限和符号链接目标，
捕获启动前已修改、运行中再次被改但 Git 状态码不变的文件。已有脏状态本身不会判污染。
污染时 contaminated=true、judge_passed=false，error 含 repository_contaminated，CLI 返回 2；
contaminated_paths 列出变化路径。judge.json 保留原始测试结果，即使测试通过也不能覆盖污染判定。
护栏不回滚、不 checkout、不修改仓库；两份 repo 快照仅包含 Git 状态、HEAD、路径及受控内容哈希。

runtime_timeout 表示执行超时，runtime_exit 表示运行时非零退出，runtime_error
表示启动或适配器异常；judge_failed / judge_timeout / judge_error 表示测试失败、
判分超时或判分异常。invalid_cost_rates 表示单价配置无效。CLI 成功返回 0，
上述失败返回 2；参数错误也返回 2。重复执行即使某次失败也继续，最终汇总退出码。
启动失败仍保存日志、差异并尝试判分；未启动不虚构 timed_out=false 或 exit_code=0。

## 实跑（2026-11-09 UTC）

原始两条记录见 [W3-E2E.jsonl](W3-E2E.jsonl)，对应 runs/index.jsonl 中同 ID 的记录。
仅各调用一次 w2a-001，没有改 prompt、测试或补丁。

| 运行时 | 版本 | 耗时 | agent 退出 | 测试 | diff | tokens |
| --- | --- | ---: | ---: | --- | ---: | --- |
| Hermes | v0.23.0 | 36.5s | 0 | PASS，11 中 0 失败 | 1148 字节 | 235,020 in / 2,715 out |
| Codex | 0.166.0 | 35.9s | 0 | PASS，11 中 0 失败 | 2921 字节 | 7,564 total（分项缺失记 null） |

两次均 `contaminated=false`、`contaminated_paths=[]`，`repo_head_before == repo_head_after`。
费用单价未配置，`cost_estimate_usd` 记为 null。

早先一轮在 Codex 自身沙箱内执行的尝试（Hermes 无法创建 install lock、Codex 无法初始化
app-server）已作废：那是运行环境初始化失败，不能解释为模型解题能力，也未计入上表。


## 已知限制

当前是目录隔离，不是对抗恶意 agent 的安全隔离：同 UID 仍可越界读写任务、仓库和 baseline，root 也可绕过只读权限；prompt 前言只是行为约束。
真正的隔离要靠容器、只读仓库挂载及独立权限。完整性护栏是前后检测，不能发现先修改再还原的瞬时写入，
不检测被 Git 忽略的文件内容或已有未跟踪文件的内容变化；并发人工改动也会被判污染。
隐藏测试仅由 judge 从独立临时目录执行，仍沿用 W1 的权限限制。生产评估需要更强隔离。
超时清理覆盖同一进程组，主动脱离进程组的程序不在保证范围内。
文本 diff 覆盖新增、删除、修改及无末尾换行；二进制仅记录差异提示，
不保证重建二进制内容；不跟踪权限和符号链接变化。忽略 .git、__pycache__、.pytest_cache。
索引适合单进程顺序执行；不提供跨机器协调。默认运行产物在仓库外，交付记录另存 docs/。


## 隔离修复后的实跑

修复后在沙箱外从仓库根执行，已完成：

```bash
python -m aqe run --task tasks/w2a-001 --runtime hermes --condition base --repeat 1 --timeout 600
python -m aqe run --task tasks/w2a-001 --runtime codex --condition base --repeat 1 --timeout 600
```

正常隔离预期：contaminated=false、contaminated_paths=[]、repo_head_before 等于 repo_head_after；
workspace 有有效修改时 diff_bytes>0。judge_passed 由原有测试决定，不保证 agent 通过。
缺失 tokens_total 和未知 cost_estimate_usd 均为 null。若任务源或受控文件被改，
即使原始测试通过也必须 contaminated=true、judge_passed=false，并记录路径。
`tests/test_runner.py` 的假进程测试在临时 Git 仓库验证两条路径，不改真实 tasks/。
