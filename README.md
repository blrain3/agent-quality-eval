# agent-quality-eval

给 coding agent 做质量保障的实验框架：固定任务、隔离判分、注入服务端故障，量化成功率、成本与恢复行为。

> 状态：规划阶段（v0.1）。需求见 [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md)，计划见 [docs/PLAN.md](docs/PLAN.md)。代码尚未实现。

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
runners/    运行时适配器（hermes、codex）
judge/      隔离判分
faults/     故障注入代理
report/     指标与报告生成
docs/       需求与计划
```

## 快速开始（待实现）

```bash
make demo     # 跑通一个任务的最小闭环
make report   # 从已有 JSONL 重建报告
```

## 能证明什么

- 在 8 个任务、2 个运行时、3 类故障、单机环境下的相对差异

## 不能证明什么

- 不能外推到其他任务集、其他模型或其他网络环境
- 不评价哪个模型"更好"，只报告本环境下的观测结果

## 许可

自有代码 MIT；任务来源与许可证逐条记录在 `tasks/<id>/SOURCE.md`，未授权内容不纳入。
