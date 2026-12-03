# 独立测试验证（2026-12-03）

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
