# agent-quality-eval

给 coding agent 做质量保障的实验框架：固定任务、隔离判分、注入服务端故障，量化成功率、成本与恢复行为。

> 状态：W3 运行器已实现，支持 Hermes / Codex 单任务执行与判分。需求见 [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md)，计划见 [docs/PLAN.md](docs/PLAN.md)。

## 解决什么问题

- 同一模型在 Hermes 和 Codex 两个运行时里表现差异多大？没有可比数据。
- 遇到 429、超时、流式断连时，agent 会崩、会静默失败，还是重复执行？恢复要几轮、多花多少钱？没有量化。

## 设计要点

- **固定**：任务 commit、模型、提示词哈希、依赖锁、镜像 digest 全部落盘
- **隔离**：隐藏测试只在独立判分容器挂载，agent 无权读写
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
进程 chmod 或 root 写入，也不提供对抗恶意 Python 代码的隔离。容器与只读挂载的安全边界尚未实现（代码保留 TODO）。`make report` 尚未实现。

## 能证明什么

- 在 8 个任务、2 个运行时、3 类故障、单机环境下的相对差异

## 不能证明什么

- 不能外推到其他任务集、其他模型或其他网络环境
- 不评价哪个模型"更好"，只报告本环境下的观测结果

## 许可

自有代码 MIT；任务来源与许可证逐条记录在 `tasks/<id>/SOURCE.md`，未授权内容不纳入。
