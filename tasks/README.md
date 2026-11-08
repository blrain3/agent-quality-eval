每个任务一个目录，结构：

```
<task-id>/
  task.yaml        # id/type/repo/commit/entry/budget_usd/timeout_s
  prompt.md        # 给 agent 的原始需求，不含答案线索
  tests/           # 隐藏测试，判分时才挂载
  solution.patch   # 参考答案
  baseline_fail.patch  # 错误补丁（能跑但不满足测试）
  SOURCE.md        # 来源与许可证
```
