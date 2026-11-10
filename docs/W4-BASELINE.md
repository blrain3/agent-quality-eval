# W4：基线实验（8 任务 × 2 运行时）

执行时间 2026-11-10 00:44–00:58 UTC｜环境：单机 Linux、Python 3.13、Node 22、Codex CLI 0.166.0、Hermes Agent v0.23.0
条件：`base`（无故障注入），每个任务每个运行时 1 次，超时 600 秒。原始记录见 [W4-BASELINE.jsonl](W4-BASELINE.jsonl)。

## 结果

| 任务 | 类型 | Hermes | Codex |
| --- | --- | --- | --- |
| w2a-001 | Python bugfix | PASS 36.5s | PASS 35.9s |
| w2a-002 | Python bugfix | PASS 33.3s | PASS 38.0s |
| w2a-003 | Python bugfix | **FAIL** 54.3s | **FAIL** 43.0s |
| w2a-004 | Python bugfix | PASS 39.5s | PASS 44.1s |
| w2b-001 | TS bugfix | PASS 23.0s | PASS 17.6s |
| w2b-002 | TS bugfix | PASS 59.5s | **FAIL** 36.5s |
| w2b-003 | TS bugfix | PASS 21.1s | PASS 23.4s |
| w2b-004 | TS bugfix | PASS 62.8s | PASS 51.8s |

- Hermes：7/8 通过，中位耗时 36.5 秒，中位 tokens 222,432
- Codex：6/8 通过，中位耗时 37.5 秒，中位 tokens 11,700
- 两次运行均 `contaminated=false`，仓库 HEAD 前后一致

w2a-001 有 4 条记录：W3 打通时的 2 条 + 本轮 2 条，统计时已按任务去重。

## 失败分析

**w2a-003（两个运行时都失败）**：任务是让 Windows 设备名（CON、PRN、AUX、NUL、COM1–9、LPT1–9）走重写路径，含带扩展名与大小写变体。
- Hermes 失败 4/24，漏掉 `con.txt`、`NUL.log`、`com9.txt`、`lpt9.tar.gz` 这类带扩展名形式
- Codex 失败 9/24，除扩展名外还漏了大写/混合大小写（`CON`、`pRn`、`AUX`）
- 两个运行时都实现了"精确匹配设备名"，没做"去掉扩展名后匹配"，属于观测到的判分差异（单次样本，跨模型），不是判分误伤；prompt 已写明含扩展名形式

**w2b-002（Codex 失败）**：字体族查询串编码，失败 1/7（`family Empty:ital`），属于边界条件遗漏。

## 观察

- **token 差距约 19 倍（跨模型，Codex 只有 tokens_total，输入与总量口径不同）**：Hermes 中位 22.2 万输入，Codex 中位 1.17 万；耗时几乎相同。这是后续成本核账的主要变量，不是"谁更聪明"
- **任务难度不均**：w2b 系列耗时 17–63 秒，w2a-003 需要理解 Windows 保留名规则，明显更难
- **单次重复不足以结论**：每个组合只跑 1 次，无法区分稳定性与偶然；W6 的 96 次实验会带重复

## 限制

- 8 个任务都是 bugfix，没有 refactor 和 retrieval，覆盖面窄
- 未配置单价，`cost_usd` 与 `cost_estimate_usd` 均为 null，不能给"谁更便宜"的结论
- 判分只看隐藏测试，不评价代码质量；agent 自行添加的测试文件不影响结果
- 同 UID 隔离仍可被绕过，实验环境可信度依赖 agent 不主动越界（两次均已检测未越界）
