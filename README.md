# agent-quality-eval

用固定修复任务和故障注入，比较 Hermes / Codex 的任务通过、耗时与恢复行为。

> 状态：实验阶段完成（W7 补充）。84 个回归测试通过。需求见 [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md)，收尾方案见 [docs/EXECUTION-PLAN.md](docs/EXECUTION-PLAN.md)。

## 它回答什么问题

1. 同一个模型换运行时，通过数会变吗？→ [W7 同模型对照](docs/W7-SAME-MODEL.md)
2. 换成相同模型后，耗时和 token 差多少？→ 同上
3. 429、超时、流式中断这些现象，能不能和"代理路径开销""任务本身难"区分开？→ [W5 验证](docs/W5-VALIDATION.md)、[W7 补充](docs/W7-SUPPLEMENT.md)

## 30 秒看懂

8 个任务 × 2 次重复，模型固定 `gpt-6.1-sol`，`base` 条件（无故障注入）：

| 运行时 | 通过 | 耗时中位 | tokens 中位 |
| --- | --- | ---: | ---: |
| Hermes | 12/16 | 100.9s | 169,370 |
| Codex | 12/16 | 40.0s | 11,098 |

小样本，两个运行时的 provider 路径不同；相同通过数不代表等效；token 不是账单。完整数据与区间见 [W7 报告](docs/W7-SAME-MODEL.md)。

## 快速开始

需要 Git、Make、Python 3.13、Node 22。

```sh
python3 -m venv .venv
.venv/bin/pip install pytest==8.4.2 -r requirements-w6.txt
npm ci
make demo          # 正确补丁判分通过、错误补丁被拒，输出 DEMO OK
```

跑一次真实任务（需要模型访问权限）：

```sh
AQE_RUN_ROOT=/tmp/aqe-public \
AQE_CODEX_MODEL=gpt-6.1-sol \
.venv/bin/python -m aqe run --task tasks/w2a-001 --runtime codex \
  --condition base --repeat 1 --timeout 600 --budget-usd 1
```

结果写入 `$AQE_RUN_ROOT/index.jsonl`。判分不保证通过；预算为事后判定，费用未知时记 `null`。

故障注入需要先在 Hermes 配置里加一个专用 provider，方法见 [W5 可行性验证](docs/W5-FEASIBILITY.md)。

## 目录

```
tasks/     任务定义：prompt、隐藏测试、正误补丁、来源与许可
aqe/       运行器 CLI、Hermes/Codex 适配器、故障注入代理
judge/     隔离判分（pytest / node）
report/    从 JSONL 生成汇总报告
tests/     回归测试（84 项）
docs/      实验记录、报告与分析边界
```

## 限制

- 判分隔离是目录隔离 + 只读权限，**同 UID 不构成安全边界**；容器化是 TODO
- 任务全部是单文件 bugfix，没有重构与检索类任务
- 实验按条件串行执行，未随机化顺序；样本量小，区间宽
- Codex 只能做 CONNECT 层延迟，应用层 429 / 流断需要 MITM，未实现
- 只统计判分通过与否，不评价代码质量；未测真实费用

## 许可

自有代码 MIT，见 [LICENSE](LICENSE)。任务取自上游仓库的部分逐个记录在 `tasks/*/SOURCE.md`。
