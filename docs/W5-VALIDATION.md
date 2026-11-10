# W5：故障注入验证（实跑）

2026-11-10 03:43–03:45 UTC，沙箱外单机执行。任务 `w2a-001`，各条件各 1 次。原始记录见 [W5-SAMPLES.jsonl](W5-SAMPLES.jsonl)（早期沙箱内样本已作废，不复用）。

## 结果

| 运行时 | 条件 | 注入 | 后续请求 | 判分 | 耗时 | tokens | diff |
| --- | --- | --- | ---: | --- | ---: | ---: | ---: |
| Hermes | rate_limit（429） | 是 | 8 | PASS 11/11 | 26.8s | 156,907 | 1380 B |
| Hermes | timeout（延迟 120s） | 是 | 8 | PASS 11/11 | 28.4s | 157,319 | 1257 B |
| Hermes | stream_drop | **否** | 0 | PASS 11/11 | 27.1s | 157,206 | 1402 B |
| Codex | timeout（CONNECT 持有 60s） | 是 | null | PASS 11/11 | 38.8s | 20,299 | 2905 B |

四次均 `contaminated=false`，仓库 HEAD 前后一致。

## 能得出的结论

- **Hermes 会对 429 与超时继续请求**：两次注入后各出现 8 次后续请求，最终完成并判分通过。耗时相对基线（24–37 秒）没有明显增加，token 也在基线区间内
- **限流不必然导致失败**：手工预跑时同类注入判分失败（2/11），正式 run 通过；注入点与重试窗口可能影响结果，单次样本不足以定论
- **Codex 的 CONNECT 延迟没有可观测影响**：注入成功，仍在 38.8 秒内完成。CONNECT 只延迟 TCP 连接，无法保证命中承载推理的连接，也不能推断重试次数，故 retry 字段记 null

## 不能得出的结论

- **stream_drop 未验证**：`fault_injected=false`，本次 Hermes 没走流式分支，代理没有可切断的 SSE。要测流断，先确认运行时确实启用 streaming
- **Codex 的 429 与流断无法测**：ChatGPT 后端走 TLS，需 MITM 改响应，本轮不做
- **8 次后续请求 ≠ 8 次模型重试**：可能包含模型发现、连接复用等辅助流量

## 方法

- 代理只监听 `127.0.0.1:17863`，上游 `http://127.0.0.1:7863/v1`
- Hermes 通过专用 provider `aqe-fault` 指向代理；该条目需手工存在，AQE 只检测不修改用户配置
- 注入点为第 1 次请求；注入次数与计划不符时 CLI 非零退出
- 每次 run 保存 `requests.jsonl`、`faults.jsonl`、`result.json`、`judge.json`、`diff.patch`

## 与历史文档的差异

早期版本用临时 `HERMES_HOME`，实测会尝试启动第二个 gateway 并失败（`the host gateway already serves profile 'default'`），该方案已移除。相关历史样本不再作为证据。
