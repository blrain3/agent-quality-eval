# agent-quality-eval

给 coding agent 做质量保障的实验框架：固定任务、隔离判分、注入服务端故障，量化成功率、成本与恢复行为。

> 状态：W6 批量矩阵与离线报告已实现，支持 Hermes / Codex 执行与判分。需求见 [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md)，计划见 [docs/PLAN.md](docs/PLAN.md)。

## 解决什么问题

- Hermes 和 Codex 的运行时+模型组合表现差异多大？没有可比数据。
- 遇到 429、超时、流式断连时，agent 会崩、会静默失败，还是重复执行？恢复要几轮、多花多少钱？没有量化。

## 设计要点

- **固定**：任务 commit、模型、提示词哈希、依赖锁等元数据用于审计；判分采用目录隔离 + 只读权限，容器化是 TODO
- **隔离**：隐藏测试采用目录隔离 + 只读权限；容器化是 TODO，同 UID/root 不构成安全边界
- **注入**：HTTP 代理按"第 N 次请求"触发 429 / 超时 / 流断，记录重试行为
- **可审计**：每个汇总数字都能回溯到 JSONL 原始记录；缺失字段写 null，不填 0

## 目录

```
tasks/      任务定义（task.yaml + prompt.md + tests/ + solution.patch）
aqe/        CLI 与运行时适配器（hermes、codex）
judge/      隔离判分
faults/     故障注入代理
report/     指标与报告生成
docs/       需求与计划
```

## Quickstart（W3）

使用仓库现有 `.venv/bin/python`（pytest 8.4.2），需要 Git、Make；不使用 Docker，不安装额外依赖。

```bash
make demo     # 正确补丁 PASS + 错误补丁 FAIL，最后输出 DEMO OK
make check    # 判分器与运行器单元测试
make clean    # 清理 runs/
```

端到端执行（仅使用一个任务，各运行一次）：

```bash
.venv/bin/python -m aqe run --task tasks/w2a-001 --runtime hermes --condition base --repeat 1
.venv/bin/python -m aqe run --task tasks/w2a-001 --runtime codex --condition base --repeat 1 --timeout 900 --budget-usd 1.0
```

可用 `AQE_HERMES_MODEL` / `AQE_CODEX_MODEL` 固定模型，否则沿用运行时默认。
结果见 `runs/index.jsonl`；每次执行独立保存 workspace、agent.log、diff.patch 和判分。
**预算仅在结束后判定，不是实时中断**；未知用量或费用写 null，不能当作零费用或预算内。
超预算返回非零退出码。单价配置、字段、失败分类及实跑环境限制见
[W3-RUNNER.md](docs/W3-RUNNER.md)。

单独准备与判分：

```bash
.venv/bin/python scripts/prepare_run.py --task tasks/demo-000 --run-id example --apply tasks/demo-000/solution.patch
.venv/bin/python judge/judge.py --task tasks/demo-000 --workspace runs/example --json
```

准备脚本输出绝对路径；省略 `--run-id` 时生成随机 ID，已有目录不会覆盖。
省略 `--apply` 得到原始有 bug 的 workspace。补丁路径相对调用目录解析。
判分 CLI 通过退出 0，失败（含超时）退出 2；JSON 的 `exit_code` 是 pytest
子进程退出码，超时未获得正常退出码时为 `null`，并包含 `reason: timeout`。

任务格式见 `tasks/demo-000/`：`workspace/` 为自包含初始项目；`prompt.md`
为 agent 需求；`tests/` 为隐藏测试；`solution.patch` 和 `baseline_fail.patch`
分别为正确及错误补丁；`SOURCE.md` 记录来源及许可证。`task.yaml` 使用简单的
顶层标量字段：`id`、`type`、`repo`、`commit`、`entry`、`budget_usd`、
`timeout_s`、`tests_dir`（W1 固定为 `tests`）。`commit` 为框架基线，任务初始
内容以版本控制下的 `workspace/` 为准。任务预算字段作元数据；W3 执行预算由 CLI 的 --budget-usd 指定。

补丁用 `diff -u --label a/pricing.py --label b/pricing.py original fixed`
生成（存在差异时退出码 1 属正常），相对 workspace 根目录由 `git apply --check`
检查，再用 `git apply` 应用；无需在 run 内初始化 Git 仓库。

W1 判分将测试复制到 workspace **之外**的独立临时目录，测试目录权限为
0555，文件为 0444，结束后清理。pytest 子进程以 workspace 为 cwd，禁用缓存、
自动插件加载及 workspace 配置发现，并由任务 `timeout_s` 限制执行时间；结束时
清理子进程组。单元测试在判分进程中验证测试路径与权限。

W3 已有 agent 运行器；目录分离与只读权限防止意外修改，但不能阻止同 UID
进程 chmod 或 root 写入，也不提供对抗恶意 Python 代码的隔离。容器与只读挂载的安全边界尚未实现（代码保留 TODO）。离线报告使用 `python -m report.aggregate`。

## 能证明什么

- 在 8 个任务、2 个运行时、3 类故障、单机环境下的相对差异

## 不能证明什么

- 不能外推到其他任务集、其他模型或其他网络环境
- 不评价哪个模型"更好"，只报告本环境下的观测结果

## 许可

自有代码 MIT；任务来源与许可证逐条记录在 `tasks/<id>/SOURCE.md`，未授权内容不纳入。

W5 故障注入：先看 [可行性验证](docs/W5-FEASIBILITY.md)。例：

```sh
AQE_RUN_ROOT=/tmp/aqe-runs .venv/bin/python -m aqe run --task tasks/w2a-001 --runtime hermes --condition rate_limit --inject-at 1
```

`--fault-upstream` 默认 `http://127.0.0.1:7863/v1`；Hermes 使用 `--provider aqe-fault`，仅检测原配置中的专用 provider，缺失时退出并提示按 [W5-FEASIBILITY.md](docs/W5-FEASIBILITY.md) 手动添加；不修改配置、不创建临时 home。Hermes 固定监听 `127.0.0.1:17863`，只串行运行，端口冲突直接失败。`--fault-delay` 默认 120 秒，必须大于实际客户端超时；AQE `--timeout` 是整个进程期限。HTTP 的 `retry_same_request` 表示后续是否出现相同 method/path/body，`retry_any` 表示是否出现任何后续请求，`retry_count` 统计全部后续请求（包含运行时内部重连，首次成功后仍计数），不是模型重试次数。非 base 运行注入事件数必须为 1，否则 CLI 非零退出。Codex 仅支持 CONNECT 延迟，TLS 不解密，重试字段均为 null，不支持 429/应用流断；其代理使用操作系统分配的 loopback 端口。验证方法与待实跑状态见 [W5-VALIDATION.md](docs/W5-VALIDATION.md)。

`requests.jsonl` 记录全部请求；`faults.jsonl` 只记录实际故障，单次计划应为 1 行。重试按相同 method/path/body 在首次成功前的再次请求计数；没有模型内容或认证日志。CONNECT 内部请求和流事件不可见；需要结合 agent.log 判断恢复。`stream_drop` 只对上游 SSE 响应注入，使用不完整的 chunked 编码断流；非 SSE 不假造成功。`base` 的新增故障指标为 null。代理退出打印汇总。

## W6：批量矩阵与离线报告

运行步骤、估时、恢复规则及统计口径见 [W6-PLAN](docs/W6-PLAN.md)，报告结构与禁止事项见 [W6-REPORT-TEMPLATE](docs/W6-REPORT-TEMPLATE.md)。
矩阵为 Hermes 64 次 + Codex 32 次，通过 `matrix.yaml` 配置；真实 runtime 请在沙箱外运行。

```sh
python scripts/run_matrix.py --dry-run
python scripts/run_matrix.py --runs /tmp/aqe-w6-runs --resume
python -m report.aggregate --index /tmp/aqe-w6-runs/index.jsonl --out docs/W6-REPORT.md
```
