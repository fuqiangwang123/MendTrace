# 独立测试验证（2026-12-03）

> 历史首轮记录保留；当前人工体验准备轮结论见本文追加末节及[审计覆盖](AUDIT_COVERAGE.md)。真实人工验收始终另记。


所有数字只来自本轮运行；不复用历史 1438/92/8 项结果。原始日志留 `.local/audit-20261203`，不上传运行状态、Memory、私有路径或密钥。

## 已实际执行并通过

- 新增测试：`.venv/Scripts/python.exe -m pytest tests/test_config_secret_repr.py -q`：2 passed，1.50 秒。
- Docker 引擎：`docker version --format '{{.Server.Version}}'`：29.10.1。
- 独立公开快照：按 git ls-files 加本轮新增测试复制，保留已有未跟踪模块；执行 scripts/build_executor.py 成功，新镜像 sha256:98bbf6d4e1d84058b8318c67d5a4dea94eac2e6ee0d2505f50f8230aff087b57。构建日志 build.log、输入 inventory.json、实际 image.json；构建成功不代表隔离验收通过。
- 新虚拟环境创建和安装 wheel、pytest 成功，具体命令/退出码在 package-commands.json；安装包业务验证单独记录，不把安装成功当业务通过。
- 起点远端 develop SHA 实际查询一致；起点 CI47053881541 completed/success，仅是起点证据，不是本轮修改的 CI。
- 独立 wheel：124个源码文件逐字节一致，43 passed、1 skipped、1 warning（anyio 已导入无法重写），16.98秒；installed-wheel.log，退出0。
- 隔离构建 sdist/wheel、Twine 及分发检查退出0：sdist330项、wheel131项，分别记录 distributions.log、twine.log、distribution-check.log。
- 新八题完整准入、脚本运行与报告复算：8/8 verified，16请求、24动作、0工具失败，逐题耗时合计221.312秒，evidence_issues=[]。eight.log/eight-summary.json；Token和费用均null，不是真实模型成绩。
- Ruff、compileall、pip check 单独执行通过；工程检查64文档、116链接、12规格、38依赖、74子任务，无问题。
- 指定 Docker 门禁：92 passed，1102.81秒，docker.log/docker.xml，实际退出0。使用 image.json 中的本轮镜像，完整16文件清单与 .github/workflows/ci.yml 的 Docker 作业一致。实际选项为 `-q --require-docker --docker-image-id <image.json中的image_id> --basetemp=.local/ad-tmp --junitxml=.local/audit-20261203/docker.xml`。
- 配置扩大复验：`python -m pytest tests/test_config_secret_repr.py tests/unit/test_controlled_config.py -q --junitxml=.local/audit-20261203/config.xml`，11 passed，0.77秒。
- 工程链接回归与配置组合：`python -m pytest tests/test_audit_public_links.py tests/test_config_secret_repr.py -q`，4 passed，0.16秒。修复后原工作区及公开快照工程检查均0，64文档/117链接；Ruff通过。

## 已执行但失败

首轮原工作区完整回归：1437 passed、1 failed、67 skipped、1 deselected，995.44秒。唯一失败为 test_documented_code_metrics_are_current：既有未跟踪 model_factory.py 被 rglob 纳入第125文件，而公开文档统计124文件。该草稿保留，未篡改文档数字或删除断言；另建不含草稿的公开快照完整复验。其余工程/Ruff/compile/pip check/demo均退出0，HTTP故障夹具 stderr 诊断保留。

修复后原工作区回归同样只有上述统计失败：1439 passed、1 failed、67 skipped、1 deselected，1027.49秒，证据 `.local/verification/run-biuj4u98`。公开快照的首轮工程检查另暴露 AUD-003，旧失败日志保留；修复后直接执行该快照 scripts/check_engineering.py 已退出0。完整 pytest 仍等待结束，不能把工程复验替代它。

## 修复后公开源码完整回归

公开快照执行 `python scripts/verify.py --short-temp --demo`：完整 pytest **1440 passed、67 skipped、1 deselected，847.86秒**；Ruff、compileall、pip check、Demo均退出0。JUnit及命令 JSON 在 `.local/audit-20261203/public/.local/verification/run-vgljei70`，汇总为 clean-verify.log。

该次 wrapper 总退出1，因为最先运行的旧工程链接检查已失败；运行中随后修复 AUD-003，重新执行工程检查退出0，公开快照的配置/链接组合13 passed（0.26秒）。新增2个链接用例是在全量pytest收集后加入，未算入1440，不能称该次全量有1442项通过。没有第二次重复全量；最终提交的全套含新增测试由精确SHA CI继续核验。应用源码在完整回归期间没有变更。

## 未执行或需额外条件

Linux/macOS 矩阵结果见下节；真实模型、完整性能/并发压力、全量类型检查、全量覆盖率/变异测试未执行。八题脚本全集已完成，详见上文。

## 精确提交远端完整验收

源码 `516edb68502c39636a024a1ff3139a6b63532a0c` 已普通推送 develop，[CI47073537419](https://github.com/fuqiangwang123/MendTrace/actions/runs/47073537419) 实际 completed/success，16/16作业成功。完整日志已重新取得并保存 ci-source.log。

Windows四个Python版本均1442 passed/67 skipped/1 deselected；Linux/macOS八组均1444 passed/65 skipped/1 deselected。指定Linux Docker 92 passed（161.66秒）。这些是各矩阵单次结果，不能相加当作不同测试数量。最终完整矩阵包含本轮新增4个测试用例，补齐本地新增链接测试单独执行的边界。打包/安装、Ruff及工程门禁同源通过。真实模型未运行。后续纯文档回执CI不冒充这次完整矩阵。

过程只读命令曾误读不存在的 tests/test_config.py、tests/integration/test_task_storage.py；已转向实际 test_core、unit/test_controlled_config、unit/test_database。这些失败不是产品测试失败，也未计通过。


## 最终人工体验准备轮（2026-12-03）

环境：同一Windows持久项目.venv、Python3.11.1、PowerShell7；Docker Linux Server29.10.1。私有证据 `.local/final-hands-on-20261203`。执行前检查verify/conftest、CLI脚本分支和夹具，无真实模型调用；公开快照排除保留的未跟踪工厂草稿。

- 类型：`python -m mypy --check-untyped-defs mendtrace`，退出1，公开124源码139条/43文件；不是通过。原工作区125文件同139条。mypy.log含全部诊断，分类见ISSUE_REGISTER。无既定mypy门禁，没有引入宽泛ignore或弱化规则。
- 受影响测试：`python -m pytest tests/test_hands_on_fixture.py tests/unit/test_policy_approvals.py tests/unit/test_budget.py tests/integration/test_model_budget_faults.py -q`，34 passed/0 failed/0 skipped，29.26秒，focused.xml/log。后续中文Prompt与编码修正的最终3项另验，不能与34简单相加。
- 本轮独立安装：公开快照build、Twine、check_distribution均退出0；独立wheel安装成功，124包源码逐字节一致；`python -I tests/check_installed_wheel.py ...whl`，43 passed/1 skipped/1 anyio插件重写warning，17.73秒，installed-wheel.log。不是模型效果证据。
- 首次单文件Docker脚本实验独立verified：2次脚本调用、2轮，26.266秒；未知usage/费用保留null。随后离线命令矩阵含单/多文件、Skills、Memory各自真实Docker独立验证，审批拒绝按预期退出2、未改业务文件；终态run没有新执行。完整命令及预期退出码在cli-commands.json，不把有意失败的基线测试算产品回归失败。
- 镜像复用上一轮公开核心源码一致的不可变ID（本轮未改mendtrace包），实际Server重新连通。没有重复整套92项本地Docker和8题全集；新增体验资源走真实Docker，最新提交CI执行完整指定Docker门禁。历史8/8仍只作历史工程证据。
- Ruff/工程链接当前通过；完整回归、最终fixture与提交CI结果见本节后续回执。

试运行失败保留：初版外部pytest从错误cwd执行产生src导入失败（退出2，非预期基线失败）；切换source/checkout运行后获得预期失败/通过。缓存造成源dirty的拒绝通过夹具.gitignore修正；中文Prompt新增后Windows默认GBK读文件造成2 failed/1 passed，测试显式UTF-8修正后另验。没有删断言、改核心策略或把异常当通过。

真实模型、实际API连接/usage/余额/效果、人工验收均未执行；所有案例待本人，专项压力依本轮范围不执行。没有做新的Linux/macOS本地验证，跨平台结果只按最新CI实际状态记录。


### 本轮本地最终回执

公开快照执行 `python scripts/verify.py --short-temp --demo` 总退出0；完整pytest **1445 passed、0 failed、67 skipped、1 deselected，814.10秒**，工程/Ruff/compileall/pip check/离线demo全部退出0，证据public/.local/verification/run-fhkqzay_。这是本轮新运行，非沿用历史数字。回归开始后体验资源进行了缓存忽略/中文Prompt/UTF-8测试修正，核心包124文件未变；最终资源另经3 passed（15.84秒）及49/49离线命令预期退出复验，最终精确提交全套以远端CI为准，不称本地快照等于最终字节。

最终fixture `python -m pytest tests/test_hands_on_fixture.py -q`：3 passed/0 failed/0 skipped，fixture-utf8.xml。49条离线命令（含预期失败的基线/拒绝）全部符合预期，覆盖单/多文件、终态重复、显式Skills/Memory、确认前后/禁用、索引、取消/检查及导出；单/多文件修复与两个增强均独立verified，无API。完整PowerShell手册25个代码块Parser检查0错误；真实API行只作语法/参数与源码校验，不执行。

最终暂存候选重建sdist/wheel、Twine、分发私有边界检查均退出0：sdist350项、wheel131项。候选Gitleaks8.30.1扫描退出0无命中；不是绝对无秘密证明。提交新增历史扫描和精确CI在提交后核验。未改模型接口/核心安全代码，未做专项压力，未重复本地92项或八题全集；远端指定Docker门禁另记录。


### AUD-006 兼容修正的后续验证

前述1445项为兼容修正之前的本轮完整回归，不能替代新代码验证。新增显式关闭思考选项后，在不含草稿的兼容快照对模型/配置/故障/内核/chat/LiteLLM/凭据与夹具组合复验 **124 passed，24.39秒**；随后扩展真实OpenAI SDK本地HTTP参数检查，与模型/配置/故障组合 **33 passed，10.51秒**。两组有重叠，不相加为新测试总量。HTTP仅127.0.0.1、假Key、trust_env=False；验证thinking字段在HTTP JSON中实际出现/默认不出现，503只请求一次，无SDK隐式重试；没有真实服务请求。

mypy新快照仍139 errors/43 files/124源码；Ruff/工程检查通过，重新Build/Twine/分发边界均退出0，代码行数在公开快照重算后回写，保留未跟踪草稿。原工作区一次内核组合120 passed/1 failed：仅现有草稿导致source-count期望125，与公开124不符；未删除草稿或降低断言，公开快照同断言通过。新代码精确完整回归/跨平台/Docker/安装以其后续提交CI为准。


### 兼容修正精确源码CI与交付回执

源码 **7167db4288d0c45fcdc0f035b096ffe247539d23** 已普通push develop，[CI47090230041](https://github.com/fuqiangwang123/MendTrace/actions/runs/47090230041)实查completed/success，**16/16作业全部success**。覆盖Linux/macOS/Windows × Python3.10–3.13、指定Docker、lint、打包与安装。已抽取代表完整日志：Windows3.11 **1451 passed/67 skipped/1 deselected**（249.75秒）；Linux3.11 **1453 passed/65 skipped/1 deselected**（57.45秒）；macOS3.10 **1453 passed/65 skipped/1 deselected**（225.46秒）；Docker **92 passed**（133.49秒）。矩阵不能相加当不同测试总量，也不外推任意系统配置。

新模型修正wheel再次独立安装验证：124源文件逐字节一致，43 passed/1 skipped/1 anyio重写warning，15.44秒，compat-wheel.log。源提交4c335d8的CI47089104522也已completed/success；它不代替后续模型修正7167db4的门禁。旧回执7a45c19的CI47074933758已解除TLS遗留。CLI查询曾TLS超时，使用GitHub连接器实际取得状态/作业/日志，非推测成功。

候选及7a45c19后两项提交历史Gitleaks均退出0无命中；未跟踪工厂草稿不提交。main仍c5d1127，未合并、打正式标签或Release。最终纯文档回执的轻量CI在其提交后另验，最终交付说明列实际SHA/状态，不用旧源码绿色冒充新提交。

本轮停止边界：用户指南/人工环境已可用；139条类型诊断和审阅覆盖限制如实保留；全部真实模型案例待本人；无真实模型API请求或相关消费，无专项压力。正式发布仍未放行。
