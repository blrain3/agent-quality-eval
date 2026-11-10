# W5 可行性与实现边界

Hermes 使用专用 `aqe-fault` provider。用户已在沙箱外验证 429 后继续请求并最终输出 `OK`；AQE 适配器修复后的完整任务实验仍由用户实跑。临时 `HERMES_HOME` 不可行：它尝试启动第二个 gateway，报 `Gateway could not start ... the host gateway already serves profile 'default'`，8 秒内退出且注入 0 次。不得将 CONNECT 连接故障当作 HTTP 429 或 SSE 流断。

| 运行时 | rate_limit | timeout | stream_drop |
| --- | --- | --- | --- |
| Hermes | HTTP 429 + Retry-After | HTTP 请求延迟 | 实际 SSE 响应中断；非 SSE 不算命中 |
| Codex / ChatGPT | 需要 MITM，本轮不做 | 仅 CONNECT 延迟 | 需要 MITM，本轮不做 |

## Hermes：专用 provider

在 `/root/.hermes/config.yaml` 的已有 `providers` 下手动添加（不要重复创建顶层 `providers`）：

```yaml
providers:
  aqe-fault:
    base_url: http://127.0.0.1:17863/v1
    api_mode: chat_completions
    key_cmd: <与 workbuddy2api-la 相同>
    name: aqe-fault
```

`key_cmd` 填原 provider 的相同命令，勿填密钥。用户已添加该条目，AQE 只读取 `${HERMES_HOME:-/root/.hermes}/config.yaml` 检测 `providers.aqe-fault` 普通 block mapping（支持带引号的键）；缺失、不可读或无法识别时退出并提示手动添加。代码不追加、不改写配置，不创建临时 `HERMES_HOME`。

故障运行使用 `hermes -z "<prompt>" --in <ws> --provider aqe-fault`；`AQE_HERMES_MODEL` 可通过 `--model` 覆盖模型。基线沿用原 provider。不传 `--base-url`。

代理固定监听 `http://127.0.0.1:17863`，上游默认 `http://127.0.0.1:7863/v1`。按本方案使用默认上游；`--fault-upstream` 仅用于显式测试覆盖。启动服务线程前先绑定 17863，绑定失败直接报错，无端口回退；provider URL 写死，因此一次只运行一个故障进程。

用户提供的沙箱外实测证据：

- `requests.jsonl` 共 6 条。
- `faults.jsonl`：`{"sequence":1,"type":"rate_limit","retry_same_request":false,"retry_any":true,"retry_count":5}`。
- Hermes 最终输出 `OK`：429 后观察到 5 次后续请求并成功恢复；`retry_same_request=false`，不能称为 5 次完全相同请求重试。

沙箱外验证命令见 [W5-VALIDATION.md](W5-VALIDATION.md)。代理仅监听 127.0.0.1，不持久化请求头、正文、查询参数或密钥，仅保留请求路径、状态和统计；正文哈希仅用于内存中的请求比较。

## 重试统计语义

HTTP 的 `faults.jsonl` 每次注入记录：

- `retry_same_request`：注入事件记录后，是否收到相同 method + path + body 的请求。
- `retry_any`：注入事件记录后，是否收到任何后续 HTTP 请求。
- `retry_count`：上述后续 HTTP 请求的总数；直到本次 run 结束，首次成功后仍继续计数。

这里 path 不含 query；method 与 body 参与相同请求比较。`retry_count` 是 `retry_any` 的计数，不是“模型重试”次数，包含运行时内部重连和普通后续请求。已移除含义不清的 `agent_retried`。result 的 `fault_retries_observed` 汇总 `retry_count`。未注入时计数为 0；非 base 运行要求恰好一条注入事件，否则记录错误并令 CLI 非零退出，即使 runtime 和判分成功也不算有效实验。

## Codex：仅 CONNECT 延迟

历史探测曾观察到 `CONNECT chatgpt.com:443`，说明该版本尊重代理环境。但不解密 TLS，无法区分模型发现、MCP 或推理请求；并发同目标连接不能推断为重试。CONNECT 的 `retry_same_request`、`retry_any`、`retry_count` 和结果的 `fault_retries_observed` 均为 null。

延迟命中连接不等于已证明模型客户端超时；须结合客户端日志和 deadline 单独判断。代理记录 `delay_planned_s`、`delay_observed_s`、`delay_cancelled` 和 `client_timeout_verified`（缺证据为 null）。取消的延迟不能作为完成 timeout 实验的证据。本轮不做 MITM、不伪造 Codex 429 或应用层流断。

## 流式请求识别与流断

新增 `--inject-target {any,stream}`，默认 `any` 保持按所有请求的第 N 次注入；
`stream` 只对请求 JSON 中严格为布尔值 `stream=true` 的请求计数，
`--inject-at N` 指第 N 个流式请求。非流式请求仍正常转发并记录，但不占用注入序号。
`requests.jsonl` 每行的 `stream` 为 true、false 或 null（缺失、无效 JSON 或非布尔值）。
只提取此标记，不保存正文、header、query 或密钥。`result.json` 的
`streaming_requests` 是整个故障 run 中 `stream=true` 的请求总数，包括后续请求。

请求标记不能证明上游返回 SSE。仅当目标响应的 Content-Type 为
`text/event-stream`（允许 charset 参数）时，代理完整转发前 3 个非空
`read1(1024)` 数据块，逐块 flush，然后关闭连接，不发送 HTTP chunked 结束标记。
这里 chunk 是代理读取块，不保证对应 SSE event 或上游 write 边界。
`faults.jsonl` 记录 `dropped_at_bytes`（应用数据字节，不含 HTTP 分块开销）
和 `dropped_after_chunks=3`。不足 3 块的 SSE 正常结束，不记成功注入；
非 SSE 正常转发，并在请求行标记 `injection_error=upstream_not_streaming`。

## Hermes stall 口径

历史 timeout 条件在报告中称为 stall：客户端未超时，只是等待 120s；stall 延迟转发，429 立即返回限流响应和 Retry-After。CLI 和历史数据中的 timeout 标识保持不变，不能视为客户端超时已验证。
