# W5：故障注入验证（实跑）

2026-11-10 03:43–03:45 UTC，沙箱外单机执行。任务 `w2a-001`，各条件各 1 次。原始记录见 [W5-SAMPLES.jsonl](W5-SAMPLES.jsonl)（早期沙箱内样本已作废，不复用）。

## 结果

| 运行时 | 条件 | 注入 | 后续请求 | 判分 | 耗时 | tokens | diff |
| --- | --- | --- | ---: | --- | ---: | ---: | ---: |
| Hermes | rate_limit（429） | 是 | 8 | PASS 11/11 | 26.8s | 156,907 | 1380 B |
| Hermes | stall（等待 120s） | 是 | 8 | PASS 11/11 | 28.4s | 157,319 | 1257 B |
| Hermes | stream_drop（第 3 个 chunk 后断开） | 是 | 6 | PASS 11/11 | 28.4s | 129,165 | 934 B |
| Codex | timeout（CONNECT 持有 60s） | 是 | null | PASS 11/11 | 38.8s | 20,299 | 2905 B |

四次均 `contaminated=false`，仓库 HEAD 前后一致。

## 能得出的结论

- **Hermes 会在 429 与 stall 后继续请求**：两次注入后各出现 8 次后续请求，最终完成并判分通过。耗时相对基线（24–37 秒）没有明显增加，token 也在基线区间内
- **限流不必然导致失败**：手工预跑时同类注入判分失败（2/11），正式 run 通过；注入点与重试窗口可能影响结果，单次样本不足以定论
- **Codex 的 CONNECT 延迟没有可观测影响**：注入成功，仍在 38.8 秒内完成。CONNECT 只延迟 TCP 连接，无法保证命中承载推理的连接，也不能推断重试次数，故 retry 字段记 null

## 不能得出的结论

- **Codex 的 429 与流断无法测**：ChatGPT 后端走 TLS，需 MITM 改响应，本轮不做
- **8 次后续请求 ≠ 8 次模型重试**：可能包含模型发现、连接复用等辅助流量
- **流断只验证了"断开后能恢复"**：代理在第 3 个 chunk 后断开（459 字节），Hermes 重试 6 次后完成；没有验证更早断开（首字节前）或连续多次断开的表现

## 方法

- 代理只监听 `127.0.0.1:17863`，上游 `http://127.0.0.1:7863/v1`
- Hermes 通过专用 provider `aqe-fault` 指向代理；该条目需手工存在，AQE 只检测不修改用户配置
- 注入点为第 1 次请求；注入次数与计划不符时 CLI 非零退出
- 每次 run 保存 `requests.jsonl`、`faults.jsonl`、`result.json`、`judge.json`、`diff.patch`

## 与历史文档的差异

早期版本用临时 `HERMES_HOME`，实测会尝试启动第二个 gateway 并失败（`the host gateway already serves profile 'default'`），该方案已移除。相关历史样本不再作为证据。

## 补验 stream_drop

在沙箱外执行（任务与判分阈值不变）：

```bash
aqe run --task tasks/w2a-001 --runtime hermes --condition stream_drop --inject-target stream --timeout 300
```

先检查新 run 的 `requests.jsonl` 中 `stream` 字段，以及
`result.json.streaming_requests`。若为 0，说明代理没有观察到
`stream=true`，需要先在 provider 配置开启 streaming，再重跑；
AQE 不自动修改配置，也未在当前沙箱用真实 Hermes 验证开启方式。
历史样本没有此标记，因此历史“没走流式分支”仅能确认为未成功注入，
不能证明 Hermes 没有发送流式请求。

成功要求 `fault_injected=true`、恰好一条流断事件、
`dropped_after_chunks=3` 且 `dropped_at_bytes>0`。
用 `--inject-at N` 可选择第 N 个 `stream=true` 请求。
无流式请求、未达到 N、目标返回非 SSE，或目标 SSE 不足 3 个代理读取块，
均不能算流断验证成功；未命中记录 `fault_not_injected`，CLI 非零退出。
即使判分 PASS 也不能将该 run 作为成功的流断样本。

自动测试覆盖本地假 SSE 上游、第 N 个流式请求、完整转发前三块后连接中断、
非流式请求不占序号，以及非 SSE 不注入。当前受限沙箱禁止创建 socket；
网络测试需要在允许 loopback socket 的环境执行 `make check`。
本次修改没有新增 Hermes 实跑结果，历史样本保持原样。

口径修正：Hermes 历史 `timeout` 条件称为 `stall`：客户端未超时，只是等待 120s。stall 延迟转发，不返回错误；429 则立即返回限流错误并带 Retry-After。CLI 与原始数据保留 timeout 标识，不据此声称验证了客户端超时恢复。
