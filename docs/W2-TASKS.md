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


## W2b：4 个 TypeScript 任务与 Node 判分支持

来源 `/root/quartz-work`，基线 `9f55215136172f398412b18e8348ed6c5b31de1d`。每个任务完整抽取一个文件，保留相对路径，workspace 与该 commit 原文逐字节一致，不含测试。来源仓库只读，未修改；未写 `.git`，提交由用户完成。

许可证名称 **MIT**，照抄该快照 `package.json` 的 `license` 字段。该快照没有 LICENSE 文件，各任务 SOURCE.md 如实说明，没有虚构许可证原文或版权人。这些任务定义独立的行为扩展/修复需求，不宣称为上游确认的缺陷。三个任务使用同一无外部运行依赖的 theme.ts，分别针对不同公开接口，独立判分。

| id | 原始路径 | 入口 / 考点 | 测试数 |
| --- | --- | --- | --- |
| w2b-001 | quartz/util/random.ts | randomIdNonSecure；六位 base36 量化、左侧补零、一次随机调用 | 6 |
| w2b-002 | quartz/util/theme.ts | googleFontHref；字体名编码、单权重、去重排序、斜体轴、空数组、输入不变 | 7 |
| w2b-003 | quartz/util/theme.ts | googleFontSubsetHref；Unicode 码点去重、emoji、组合字符、参数编码、标题回退 | 9 |
| w2b-004 | quartz/util/theme.ts | processGoogleFonts；CSS 引号/空白、格式映射、URL 路径/查询、去重及原文保留 | 8 |

每个 tests/ 使用 node:test + tsx，包含主路径与边界，并断言隐藏测试在 workspace 外且文件权限为 0444。两种补丁均通过 `git apply --check` 和 `patch --batch -p1 --dry-run`，再实际应用至临时 workspace 后判分。错误补丁分别为右侧补零、仅修复单权重、UTF-16 单元去重、重复字体元数据；均可正常执行并产生断言失败。原始 workspace 同样是行为断言失败，没有导入错误。

### 判分器与依赖

`judge/judge.py` 根据 task.yaml 的 runner 分派，缺省仍为 pytest；现有任务无须变更。Node 分支使用系统 **node v22.23.4**，仓库根锁定 **tsx 4.23.15 / typescript 6.0.3**。package.json / package-lock.json 记录标准 registry URL 和 integrity，不依赖本机 `/tmp` 路径；node_modules/ 已忽略。测试无需网络或构建。

正常调用 `tsx --test --experimental-test-isolation=none --test-reporter=tap`。`none` 只关闭 Node 在判分子进程内部再做的逐文件隔离，让 TAP 返回逐用例统计；整个运行仍在可超时终止的独立进程组内。沙箱禁止 tsx CLI 的内部 IPC socket，实跑遇到 `listen EPERM ... createIpcServer`；仅此错误触发 `node --import <本地 tsx loader> --test` 回退，保留相同选项和总超时预算。本文 W2b 计时包含这次尝试和回退。判分结果字段与 pytest 相同；skip/todo/cancelled 拒绝 PASS，嵌套 suite 不重复算失败用例。隐藏测试复制到 workspace 外，目录 0555、文件 0444；环境变量 AQE_WORKSPACE 指向候选源码。权限不是对抗同 UID/root 的安全边界，沿用现有隔离约束。

安装实况：网络受限且 `/root/.npm` 只读，使用已有 npm 缓存中的原始 tarball 安装，随后将锁文件规范化为 registry 来源，并用完整锁文件实际重装验证。普通 `npm ci` 的 esbuild 安装校验在沙箱报 `spawnSync ... EPERM`；本环境执行 `npm ci --cache /tmp/aqe-cache --offline --ignore-scripts` 成功：

```text
added 4 packages, and audited 5 packages in 858ms
found 0 vulnerabilities
```

跳过的只是依赖安装脚本；实际 tsx 转译和 Node 测试已通过以下验证。一般环境可使用 `npm ci`。

### 2026-11-09 实测

Python 命令全部使用仓库 `.venv/bin/python`。`scripts/verify_w2b.py` 对 4 个任务逐一验证 solution、baseline_fail、原始 workspace，断言 verdict、退出码、失败名称数、无 workspace 测试文件、每次判分小于 5 秒。以下计时覆盖完整 judge 调用（测试复制、启动、TAP 解析、清理）。任务超时为 4 秒。

| task | variant | 结果 | tests_failed / tests_total | exit_code | elapsed_s |
| --- | --- | --- | --- | --- | --- |
| w2b-001 | solution | PASS | 0 / 6 | 0 | 0.4451 |
| w2b-001 | baseline_fail | FAIL | 1 / 6 | 1 | 0.4490 |
| w2b-001 | original | FAIL | 3 / 6 | 1 | 0.4553 |
| w2b-002 | solution | PASS | 0 / 7 | 0 | 0.4945 |
| w2b-002 | baseline_fail | FAIL | 3 / 7 | 1 | 0.4668 |
| w2b-002 | original | FAIL | 4 / 7 | 1 | 0.4834 |
| w2b-003 | solution | PASS | 0 / 9 | 0 | 0.4923 |
| w2b-003 | baseline_fail | FAIL | 1 / 9 | 1 | 0.5111 |
| w2b-003 | original | FAIL | 6 / 9 | 1 | 0.4718 |
| w2b-004 | solution | PASS | 0 / 8 | 0 | 0.4559 |
| w2b-004 | baseline_fail | FAIL | 1 / 8 | 1 | 0.4798 |
| w2b-004 | original | FAIL | 5 / 8 | 1 | 0.4909 |

真实输出末行：

```text
$ .venv/bin/python scripts/verify_w2b.py
W2b: 4 solution PASS; 4 baseline_fail FAIL; 4 original FAIL
Judge elapsed: 0.4451–0.5111s
```

`make check` 包含原有 6 个测试（全部通过）及新增 9 个 Node runner 测试，覆盖计数、名称、只读/外置、PASS、断言失败、skip、todo、加载异常、超时、缺失测试、未知 runner 和嵌套 suite。真实输出：

```text
$ make check
============================== 15 passed in 4.65s ==============================
```

W2a 回归命令 `.venv/bin/python scripts/verify_w2a.py` 完整成功，保留原有脚本和任务不变。实际输出字段摘录：

```text
w2a-001 solution      PASS 0/11 exit_code=0 elapsed_s=0.3419
w2a-001 baseline_fail FAIL 3/11 exit_code=1 elapsed_s=0.3860
w2a-002 solution      PASS 0/5 exit_code=0 elapsed_s=0.3582
w2a-002 baseline_fail FAIL 1/5 exit_code=1 elapsed_s=0.3664
w2a-003 solution      PASS 0/24 exit_code=0 elapsed_s=0.3847
w2a-003 baseline_fail FAIL 6/24 exit_code=1 elapsed_s=0.4047
w2a-004 solution      PASS 0/14 exit_code=0 elapsed_s=0.3406
w2a-004 baseline_fail FAIL 3/14 exit_code=1 elapsed_s=0.3445
```

W1 demo 的两种补丁由原有 test_patch_verdict 覆盖，solution PASS / baseline_fail FAIL。`git diff --check` 无输出、退出 0。
