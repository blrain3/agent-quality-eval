# 收尾执行方案

按序执行；本次仅交付方案。耗时为工作量估计。命令均在仓库根运行。

## 1．锁定证据（15分钟）

核对 `docs/W{3-RUNNER,4-BASELINE,5-VALIDATION,6-REPORT,7-SAME-MODEL,7-SUPPLEMENT}.md` 及同名样本 JSONL。历史报告不覆盖；README、博客采用下述限定口径。

执行 `.venv/bin/python -m pytest tests --collect-only -q`，应收集84项；9个任务含demo，实验只用8个。W6为96次混合模型；W7同模型32次；补充52次=16次passthrough+36次补重复，禁止混合成一个通过率。

## 2．重写 README.md（40分钟）

依次写以下七节：

1. 定位：“用固定修复任务和故障注入，比较 Hermes/Codex 的任务通过、耗时与恢复行为。”状态改为W7补充完成。
2. 三问：“同模型通过数是否不同？”“耗时与tokens差多少？”“故障现象能否与代理路径和任务难度区分？”分别链接W7同模型、同模型、补充/W5。
3. 30秒证据表：仅列下表，注明8任务×2重复、gpt-6.1-sol、base；链接完整报告。

|运行时|通过|耗时中位秒|tokens_total中位|
|---|---|---|---|
|Hermes|12/16|100.9|169,370|
|Codex|12/16|40.0|11,098|

紧邻写“小样本，provider路径不同；相同通过数不代表等效；token不是账单”。首屏不放倍数、排名。W6混合模型、宽CI（50.5%–89.8%）、P90、代理+5.6秒、2/5及逐任务结果留docs。
4. 快速开始：Git/Make、Python3.13、Node22；依次执行 `python3 -m venv .venv`、`.venv/bin/pip install pytest==8.4.2 -r requirements-w6.txt`、`npm ci`、`make demo`，应见DEMO OK。真实运行先安装并登录Codex，再执行：

```sh
AQE_RUN_ROOT=/tmp/aqe-public AQE_CODEX_MODEL=gpt-6.1-sol .venv/bin/python -m aqe run --task tasks/w2a-001 --runtime codex --condition base --repeat 1 --timeout 600 --budget-usd 1
```

模型访问权限待确认；结果查 `/tmp/aqe-public/index.jsonl`，判分不保证通过；预算事后判定，费用未知为null。
5. 目录：tasks任务、aqe运行器/代理、judge判分、report汇总、tests回归、docs证据。
6. 限制：同UID非安全隔离；仅bugfix/单机；未随机顺序；Codex CONNECT不可观察应用重试；未测代码质量。
7. 许可：根LICENSE与各任务SOURCE.md分别说明。

不要写：“提升X%”“业界首个”、无对照因果、谁更便宜。验证 `make demo`、`git diff --check`，逐个点击文档链接。

## 3．准备发布（35分钟）

新增 `LICENSE`：MIT全文，年份2026，权利人待确认；先核查 `tasks/*/SOURCE.md` 授权。`.gitignore`追加 `.env.*`、`*.pem`、`*.key`、`.aws/`、`.codex/`、`.agents/`；保留runs/。忽略不移除已跟踪文件。

执行 `git ls-files runs`（应空）、`git ls-files | rg '(\.env|\.pem|\.key|agent\.log)'`；用 `git log -p --all` 审阅历史敏感内容。执行 `rg -n '/root/|/home/|Authorization|api[_-]?key' README.md docs`，逐项区分代码字段与秘密。报告路径替换成 `<RUN_ROOT>`，JSONL若含身份信息，仅脱敏对应字段并保留run_id及指标。真实用户名逐项搜索；已泄露密钥先撤销，历史清理方式待确认，不能只删当前文件。

新增 `.github/workflows/test.yml`，只按此结构实现：

```yaml
name: tests
on: [push, pull_request]
permissions: {contents: read}
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {python-version: '3.13'}
      - uses: actions/setup-node@v4
        with: {node-version: '22'}
      - run: python -m venv .venv
      - run: .venv/bin/pip install pytest==8.4.2 -r requirements-w6.txt
      - run: npm ci
      - run: make check
```

CI不调用真实Agent；在允许loopback的环境验证84项通过。GitHub描述用定位句；topics填coding-agents、evaluation、fault-injection、benchmark、python；首屏用步骤2。

## 4．两篇博客（各90分钟）

在Quartz仓库新增 `content/agent-eval-trust.md`、`content/agent-recovery.md`（仓库路径待确认），均发布blrain.codes；每篇1200–1600字，设置title/date，链接GitHub证据。执行 `npx quartz build`，预览并检查链接后发布。

**可信度篇**，面向评测开发者。开头三句：“工作区放一个pytest.py，就可能伪造判分入口。目录只读挡不住同UID进程。120秒延迟也不等于客户端超时。”小节：判分入口／权限边界／等待与超时／证据链。引用84项回归、W6 Hermes stall中位158.73秒、计划延迟120秒；来源为 `tests/test_review_fixes.py::test_shadow_pytest`、W3、W5、W6。不能说已攻破所有判分器、已实现安全沙箱或已验证超时恢复。

**恢复篇**，面向Agent工程师。开头三句：“429之后还有请求，不代表模型重试了同样次数。代理本身也消耗时间。同模型对照里，两边都是12/16。”小节：限流响应／等待行为／流式中断／代理基线／同模型对照。引用W5的429后8次后续请求、流断3块及6次后续请求；标明历史单次样本，流式命中需按W5补验。引用补充35.9→41.5秒、+5.6秒，故障增量先与passthrough比较，不能机械扣除得到精确因果；引用步骤2表及w2a-003 base 2/5。不能断言运行时优劣、故障排序、失败全由任务导致。

## 5．面试与首发（20分钟）

写 `docs/INTERVIEW.md`，三个STAR按情境→行动→结果→限制展开：伪判分风险→入口防护→84项回归（不冒称全为安全测试）；混合模型96次→补32次同模型→各12/16；代理混淆→16次对照+36次补重复→+5.6秒、2/5。验证数字逐项回链。

五问答案落点：隔离靠谱吗→W3限制/入口回归；谁更强→W7表与JSONL；超时恢复了吗→W5口径修正；代理多慢→补充及W7-PASSTHROUGH.jsonl；失败由故障吗→补充及W7-REPEATS.jsonl。容器安全、MITM、随机化、大规模外推、真实账单、生产部署均答“没做”。

首发勾选：

- [ ] 84项通过
- [ ] demo通过
- [ ] README命令与链接可用
- [ ] LICENSE权利人和任务授权确认
- [ ] 当前及历史秘密审查完成
- [ ] 用户名/路径脱敏完成
- [ ] CI通过
- [ ] 元数据设置完成
- [ ] 两篇预览无失效链接
- [ ] `git diff --check`通过
