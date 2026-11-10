# W6 实验报告（待实跑）

> 数据来源：index 路径、artifact 根目录、run_id 区间（说明排序口径）、记录数。
> 生成时间：UTC ISO 8601。记录代码版本、runtime 版本、模型与配置快照。

## 实验范围与完成情况

写计划矩阵、实际执行/跳过/失败数；列出未执行组合及原因。区分运行成功与测试判分通过。

## 总表

runtime × condition：样本数、通过率（通过数/有效判分数）、耗时中位数/P90、tokens_total 中位数、diff_bytes 中位数。
每项写有效 n、单位和 P90 算法；不要将缺失补为零。

## 失败清单

列 run_id、task、runtime、condition、judge.json 的 failed_tests、运行错误。
区分判分失败、超时、启动失败、注入未命中与污染；无 judge 文件须明确写未知。

## 注入统计

列已知注入事件次数，retry_same_request / retry_any 的分子分母及 null 比例，streaming_requests 合计和覆盖率。
解释同签名请求与后续请求区别；CONNECT 字段不可观测；缺失 faults 文件时写明下界。

## 缺失数据

按 runtime × condition 列各字段 null/总数、比例，缺席字段计入 null。
记录缺失或不可解析的 artifacts；error=null 可表示无错误，不能笼统解释为采集失败。

## 观察、限制与复验

只描述样本支持的现象，列出任务规模、重复次数、模型/遥测口径、故障命中限制和复验需求。
每个观察指向可追溯 run_id，区分已测事实与假设。

## 禁止事项

- 不得从单次样本推因果或宣称某 runtime 普遍更可靠。
- 不得把“后续请求”叫“重试”；retry_any 仅指后续请求，不能等同同请求重试。
- 不得声称成本结论；token 数、估价字段与实际账单不等价。
- 不得将 null 当 0、未知当失败/成功、注入日志缺失当零注入。
- 不得把 W4/W5 样本或构造测试数据当作 W6 实测结果。
