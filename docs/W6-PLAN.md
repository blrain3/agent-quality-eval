# W6 批量矩阵与报告计划

本次交付代码、离线测试与模板，真实 runtime 由操作者在沙箱外执行。判分逻辑、任务内容不变。

## 矩阵与执行

`matrix.yaml` 使用合法 YAML 1.2 的 JSON 子集，无新增必需依赖；若改成常规 YAML，先 `python -m pip install -r requirements-w6.txt`。
配置包含相对配置文件的 tasks 路径、repeat、timeout（秒）、runtimes 到 condition 映射，以及每个条件的 inject-target。

| runtime | tasks | conditions | repeat | 次数 |
| --- | --- | --- | --- | --- |
| Hermes | 8 | base、rate_limit、timeout、stream_drop | 2 | 64 |
| Codex | 8 | base、timeout | 2 | 32 |

合计 96 次。Hermes stream_drop 强制 `inject-target: stream`；Codex 禁止 rate_limit/stream_drop。单次 runtime timeout=900 秒；代理仍使用 aqe 默认 inject-at=1、fault-delay=120 秒，其预配置见 [W5 可行性说明](W5-FEASIBILITY.md)。串行执行，避免 Hermes 固定代理端口冲突。

沙箱外从仓库根目录运行（python 指已安装现有测试依赖的解释器）：

```sh
python scripts/run_matrix.py --matrix matrix.yaml --runs /tmp/aqe-w6-runs --dry-run
python scripts/run_matrix.py --matrix matrix.yaml --runs /tmp/aqe-w6-runs
python scripts/run_matrix.py --matrix matrix.yaml --runs /tmp/aqe-w6-runs --resume
python -m report.aggregate --index /tmp/aqe-w6-runs/index.jsonl --out docs/W6-REPORT.md
```

正式实验应使用持久化的仓库外专用目录，避免混入 W4/W5 记录；同一 runs 目录不要并发启动矩阵。不要在已填满的目录不带 --resume 再启动，否则会追加新样本。
每次通过 `python -m aqe run` 调用已有入口，不复制 run 或 judge 流程。计划总数由配置计算。

## 预计时间与 token

按当前中位耗时 Hermes 28 秒/次、Codex 38 秒/次：64×28=1792 秒，32×38=1216 秒，共 3008 秒，即 **50 分 8 秒**。这是串行粗估，不是均值预测或完成保证；判分、启动和故障长尾可能增加总时长，建议预留 60–90 分钟并观察实际进度。全部耗尽 900 秒 runtime 限额即约 24 小时，另有判分与代理收尾。

token 规划参考 [W4 基线](W4-BASELINE.md) 中位量 Hermes 222,432、Codex 11,700：64×222,432 + 32×11,700 = **14,610,048 tokens**，约 1461 万，仅为容量粗估。W5 单任务样本不代表全部任务；不同 runtime 的 usage 统计口径可能不同，缺失不补零，不据此推导费用或成本优势。实跑后以实际 tokens_total 和缺失比例替换估算。

## 失败、中断与 resume

单条非零退出、启动失败或判分失败打印 fail，继续后续条目；结束打印 success/failed/skipped，存在失败则退出码 2。dry-run 不创建目录、不启动 aqe，只显示计划及可跳过项。

现有 run_id 不含 repeat。resume 从 runs/*/result.json 读取记录，仅接受 run_id 与父目录一致的记录；同 task/runtime/condition 按唯一 run_id 字典序排序，第 k 条完整记录对应 #k。失败也占槽位，不会自动重试；仅有目录而无有效 result.json 的中断记录不占槽位。无新增索引文件，沿用 aqe 的 index.jsonl。该映射是完成记录的顺序，不是随机种子或跨目录的全局实验编号。

没有产生 result.json 的启动失败下次会补跑；完成但 index 写入前中断的记录仍会跳过，应人工核对 result.json 与 index 的 run_id 完整性后再出报告。修改任务列表、timeout 或注入设置后使用新目录，避免与旧计划混淆。需要复验已完成失败时使用新目录保留原始失败，不覆盖记录。

## 报告口径

报告只读 index 与其同目录下的 run artifacts；若 index 是副本，可用 --runs 指向原始 artifacts。重复 run_id 或非法 JSONL 直接报错以避免静默重复计算。缺失 judge/fault 文件在报告单列；仅有 index 无法还原失败测试名或请求签名观测。

通过率是 judge_passed=true / 有效布尔判分数，非零 CLI/error 单独入失败清单；未知判分在缺失节报告。数值中位数/P90 排除 null，显示有效 n；P90 为 nearest-rank，不做插值。tokens 使用 tokens_total，diff 使用 diff_bytes。字段缺席视同 null；缺失比例按 runtime/condition 分组列出所有字段。

注入次数来自 faults.jsonl 条数；retry_same_request 是相同签名再次出现的注入事件比例，retry_any 是出现后续请求的比例，各自以非 null 布尔事件为分母。CONNECT 无法观测签名，保持 null。streaming_requests 是已知 run 数值之和并标注覆盖率。缺少注入文件时注入数仅为已知下界，不能声称零注入。

遵守 [报告模板](W6-REPORT-TEMPLATE.md) 的解读边界；本阶段不生成或宣称真实 W6 实验结果。
