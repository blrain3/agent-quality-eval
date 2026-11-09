# W2a：4 个独立 Python 任务

来源仓库 `/root/.hermes/hermes-agent`，基线 commit `2bd378ed1b`，许可证名称 **MIT License**。每个 workspace 精确抽取一个原始 Python 文件，无测试、无第三方依赖。测试直接加载该文件，不执行 Hermes 包初始化，不依赖 Hermes fixture、网络或外部服务。保留原始相对路径；SOURCE.md 附完整许可证。

这些是基于指定快照的评测需求，并非宣称上游已确认的缺陷；尤其设备名兼容和缓存缩容明确扩展了原始行为约定。workspace 保留原始代码，期望行为仅由 prompt 和隐藏测试定义。

| id | 类型 | 来源文件 | 入口 | solution 耗时 / baseline_fail 耗时（秒） | 考点 |
| --- | --- | --- | --- | --- | --- |
| w2a-001 | bugfix | tools/tool_output_truncate.py | tools.tool_output_truncate.truncate_head_tail | 0.3354 / 0.3334 | 零预算切片、负预算、Unicode、头尾比例与提示格式 |
| w2a-002 | bugfix | agent/cache_bounds.py | agent.cache_bounds.evict_oldest | 0.2967 / 0.3172 | 缩容多次淘汰、按时间排序、稳定平局、关联表同步、非法容量原子性 |
| w2a-003 | bugfix | tools/environments/path_utils.py | tools.environments.path_utils.sanitize_task_id_for_path | 0.3236 / 0.3788 | Windows 设备名、大小写及扩展名、摘要防碰撞、长度与原行为兼容 |
| w2a-004 | bugfix | agent/message_content.py | agent.message_content.flatten_message_text | 0.3039 / 0.3728 | 单块与列表一致、映射与属性对象、空文本与字段优先级、标量回退 |

## 实测验证

使用 `/root/projects/agent-quality-eval/.venv/bin/python scripts/verify_w2a.py`，直接调用现有 `judge.judge.judge`，计时覆盖该次完整判分调用（复制隐藏测试、启动 pytest 子进程、解析报告及清理）。每次判分均小于 5 秒，任务 timeout_s 为 4。未修改 judge 或隔离逻辑。

两种 patch 分别相对原始 workspace 通过 `git apply --check` 与 `patch --batch -p1 --dry-run`，再用 `git apply` 实际应用到临时 workspace 后判分。baseline_fail 是可运行的错误修复：分别遗漏截断提示、按插入顺序淘汰、只识别四个完整设备名、只处理映射而漏掉属性对象。

2026-11-09 实际运行输出摘录（tests_failed / tests_total）：

```text
w2a-001 solution      PASS   0/11  exit_code=0  elapsed_s=0.3354
w2a-001 baseline_fail FAIL   3/11  exit_code=1  elapsed_s=0.3334
w2a-002 solution      PASS   0/5   exit_code=0  elapsed_s=0.2967
w2a-002 baseline_fail FAIL   1/5   exit_code=1  elapsed_s=0.3172
w2a-003 solution      PASS   0/24  exit_code=0  elapsed_s=0.3236
w2a-003 baseline_fail FAIL   6/24  exit_code=1  elapsed_s=0.3788
w2a-004 solution      PASS   0/14  exit_code=0  elapsed_s=0.3039
w2a-004 baseline_fail FAIL   3/14  exit_code=1  elapsed_s=0.3728
```

另对未应用任何补丁的原始 workspace 判分：四个任务均 FAIL（exit_code=1），失败数依次为 3/11、3/5、9/24、9/14，无导入或收集错误。

现有判分器单元测试：

```text
$ .venv/bin/python -m pytest tests/test_judge.py -q
......                                                                   [100%]
6 passed in 1.96s
```

## 提交拆分建议（由用户执行）

未写入 `.git`、未创建提交。按任务分别提交，验证脚本可随第一个任务提交，文档单独提交：

1. `feat(tasks): add zero-budget output truncation task` — tasks/w2a-001/ 与 scripts/verify_w2a.py
2. `feat(tasks): add cache capacity shrink task` — tasks/w2a-002/
3. `feat(tasks): add portable task directory name task` — tasks/w2a-003/
4. `feat(tasks): add structured message text extraction task` — tasks/w2a-004/
5. `docs: record W2a task inventory and measured validation` — docs/W2-TASKS.md
