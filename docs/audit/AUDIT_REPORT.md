# MendTrace 独立审计（2026-12-03）

> 历史首轮记录保留；当前人工体验准备轮结论见本文追加末节及[审计覆盖](AUDIT_COVERAGE.md)。真实人工验收始终另记。


本轮起点 develop / ae13649082189c441c96a4ccc048ecb54c78ee39，远程实际查询与本地一致；main 保持 c5d1127。历史测试数字不作为本轮结果。本轮本地验证已完成，最终门禁见 RELEASE_READINESS.md。

当前确认3个问题：P2一项、P3两项，已实施相应低风险修复与局部复验。公开源码完整回归1440 passed，新增工程链接2项另验通过；指定Docker92 passed，八题脚本闭环8/8 verified，独立wheel43 passed/1 skipped。不是实测真实模型成绩，也不表示所有审阅缺口已消除。

最终源码516edb6已普通推送develop；[CI47073537419](https://github.com/fuqiangwang123/MendTrace/actions/runs/47073537419)16/16成功，Windows完整1442通过、Linux/macOS完整1444通过，指定Docker92通过。新增4个测试均纳入最终矩阵。完整命令、失败及范围区别见TEST_VERIFICATION；main未合并，未创建Release。

## 范围与证据边界

已完整读取项目 AGENTS、PLANS、开发 workflow，并核对任务索引与历史进度。工作区四份个人资料及学习记录只作本地背景，不进入公开报告。当前工具目录没有 update_running_summary 工具；使用本地证据、Git 与 checkpoint 留痕。实际模型/推理强度无法从本轮工具核验，记 UNVERIFIED。

本轮是同一助手基于实际代码重新检查，未委派另一个审计员，也不声称第三方认证。全文件目录清点不等于逐行审计：十二份规格已核对验收条款，部分长篇架构/开发/规格文档只读取相关章节，尚未完成用户要求的所有核心文档全文复核。不得据此宣称“全项目完整审计已完成”。

## 实际审查的模块

| 功能 | 实际检查入口与发现 |
| --- | --- |
| F001 | runtime/contracts、validation、dispatcher；Schema 外链禁止，签名绑定先于执行，状态来自结构化结果 |
| F002 | tasks/spec、repository/git、execution/paths、policy/paths；固定 SHA、可移植路径、链接和大小写别名限制，Git 参数采用 argv |
| F003 | storage/database、tasks/recovery、read_recovery；短事务 BEGIN IMMEDIATE、外键、迁移 checksum、连接 finally 释放；unknown 写入不自动重放 |
| F004 | policy/approvals、paths、runtime/dispatcher、controller；审批绑定操作和时效，受控与 chat 分开 |
| F005 | evidence/redaction、artifacts、report；跨块脱敏、限额、工件摘要及独立判据；只保存本地原始证据 |
| F006 | models/client、single、runtime/budget、contextual/assembly、config；摘要共用预算、有限重试、未知 usage 保持未知；发现通用 Config repr 凭据问题 |
| F007 | execution/docker、paths、Dockerfile、build_executor；无网络、只读根、非 root、资源限制、不可变镜像，实际 Docker 另测 |
| F008 | tasks/controller、run_cli、verification/verifier、runner；基线复现后独立重建；成功需要真实工件、已停止资源与测试集合一致 |
| F009 | evaluation/cli、runner、admission、metrics；分母冻结、逐题持久记录、报告损坏降级；CLI 仅 scripted |
| F010 | skills/loader；显式选择、原文件 hash 与资源 hash 绑定；外部指导无授权能力 |
| F011 | indexing/query；静态 AST 提示、源码重验、损坏位置最多重建一次，不声称动态调用图 |
| F012 | memory/store、retrieval；确认修订及 hash、仓库/commit/TTL 过滤、删除旧修订正文；共享预算与来源链由集成测试验证 |

同时检查 README、当前/目标架构、依赖文档、ADR0001—0006、CI workflow、pyproject、测试 conftest、verify/check_distribution/check_installed_wheel 脚本，以及相关软件测试和 Docker 集成测试。部分大文件仅审阅相关路径，不表示每行均人工审阅。精确公共输入清单及 SHA256 在本地 `.local/audit-20261203/inventory.json`。

## 架构结论

CLI → TaskController → 原同步 Agent → BudgetedModelClient / ToolDispatcher → DockerBackend；Verifier 在新工作区重建固定基线加允许补丁；SQLite 保存事实，文件保存有摘要工件。层次职责清楚，没有为此引入第二套推理循环或远程数据库。输入为 TaskSpec、固定 commit 和控制面 Profile，输出为状态、补丁、验证及审计报告。Web API、HTTP 服务启动和网络鉴权不在正式 F001—F012 范围，不能按未实现 FastAPI 判缺陷。

通用 chat 仍能调用宿主 Shell/Hooks/MCP，这是现有明确边界；不能用于不可信仓库隔离。受控执行也不承诺抵御所有恶意 Python 同进程干扰。没有性能基准或真实模型效果数据，不能认定生产级可靠或有效。

## 测试质量与静态检查

抽查 approval、memory confirmation、database 和 eval runner 测试：包含真实 SQLite 回滚/损坏库保留/进程初始化，以及拒绝不执行、修订冲突、冻结分母、取消保留未运行项等强断言。模型调用使用 Fake/Mock 是确定性软件验证的一部分；Docker 指定门禁补充真实执行，不能把两者当模型能力评测。默认跳过 Docker 与 live，单看默认 pytest 绿色不足以放行。

Ruff 与 compileall 不是完整类型检查器。项目尚无本轮 mypy/pyright 完整验证、覆盖率/变异测试或系统性重复代码与死代码证明；并发压力、真实磁盘满/断电、多机和跨平台本轮重跑仍未完成。不把 rg 搜索命中、Exception 捕获或短函数单独计为漏洞。

## 问题及修复

详见 ISSUE_REGISTER.md；仅记录可复现问题，不将未知风险冒充已证实漏洞。没有证据支持 P0/P1 缺陷结论，但这也不等于完整排除了 P0/P1。普通低风险修复已获用户授权；未做架构重构、破坏性迁移、API 调用或系统配置修改。


## 追加：最终工程检查与人工体验准备（2026-12-03）

起点7a45c19/develop，远端一致，main仍c5d1127；旧回执CI47074933758已实际核实completed/success，解除TLS查询遗留。共享OS guard持有期间串行实施；保留唯一未跟踪model_factory草稿，不改变产品自动提交目标仓库的边界。

本轮增加9份中文用户指南、12例人工实验（10基础、2综合）、74子任务映射、个人验收/反馈模板、离线生成器及配置示例。核心业务实现不重写；补审模块、事实边界见[AUDIT_COVERAGE](AUDIT_COVERAGE.md)。新发现AUD-004文档状态问题已修，AUD-005类型欠账未修；无新确认P0/P1运行缺陷，不推断绝对无漏洞。

真实模型代码条件：OpenAI Chat Completions流式及可选LiteLLM；受控run必须--allow-api，有预算与独立Verifier；eval CLI仍只scripted。DeepSeek官方当前endpoint/模型示例来源及日期见用户指南02。本轮没有执行真实API请求、使用真实Key、付费或真实效果评测。

专项压力本轮依用户要求取消，个人原型阶段非必要；已有正常取消、预算、SQLite、资源和固定规模仓库逻辑保持原标准。正式发布和真实人工验收尚未放行；所有人工案例保持待人工验收。完整类型诊断未通过，长篇历史材料未重新逐行校对的范围已披露，不把结构清点当逐行认证。

追加兼容修正：AUD-006发现当前DeepSeek思考工具协议与受控推理剥离边界不匹配，增加显式disabled参数（Config/CLI/run/SingleAttemptModel），保留默认请求与隐私边界。不是重新开发模型层，具体离线验证及真实未验限制见TEST_VERIFICATION及用户指南02。

最终源码7167db4已push，[CI47090230041](https://github.com/fuqiangwang123/MendTrace/actions/runs/47090230041)16/16 success；新DeepSeek配置修正纳入完整矩阵。详细数量/跳过/范围见TEST_VERIFICATION。手册与体验资源已具备，类型139条未通过和非逐行审阅边界保留，真实模型均待本人，不放行正式发布。
