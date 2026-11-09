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

`runner` 默认为 `pytest`，TypeScript 任务填写 `runner: node`。Node 使用根目录锁定的 tsx / TypeScript（先 `npm ci`），测试使用 node:test，文件名为 `*.test.ts` / `*.test.mts` / `*.test.tsx` / `*.test.js` / `*.test.mjs`。推荐 `.mts` 以便隐藏目录独立于 package.json 也能使用 ESM。测试通过 `process.env.AQE_WORKSPACE` 加载候选源码；测试目录始终复制到 workspace 外，目录 0555、文件 0444。

Node 运行器指定 TAP reporter 和 `--experimental-test-isolation=none`，在判分子进程内运行用例并按用例计数。CLI 内部 IPC 在受限沙箱遭遇 EPERM 时，自动以 `node --import <本地 tsx loader> --test` 回退，仍共享同一超时预算。skip、todo、cancelled 均不能获得 PASS；嵌套 suite 不计入 failed_tests。
