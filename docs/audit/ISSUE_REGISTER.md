# 问题清单（2026-12-03）

## AUD-001 / P2 / 已修复，公开源码完整回归通过

- 位置：mendtrace/config.py:30，Config.api_key 字段。
- 复现：使用假密钥构造 Config，然后 repr(config)，修复前对象文本包含该值；不需要网络调用。
- 根因：dataclass 字段默认 repr=True，ControlledConfig 已防护而通用 Config 未防护。
- 影响：将配置对象用于诊断或日志可能泄露密钥；本轮未证实已发生真实泄露。
- 修复：field(default="", repr=False)，保留 API 读取行为。
- 验证：tests/test_config_secret_repr.py 对 Config/ControlledConfig 参数化测试，断言凭据仍能读取、repr 不含凭据及 api_key 字段；局部 2 passed。全部回归结果见 TEST_VERIFICATION。

## AUD-002 / P3 / 主要入口已修复，历史正文保留

- 位置：docs/architecture.md、docs/target_architecture.md、PLANS.md 第6节、docs/development/dependencies.md。
- 复现：架构原文声称不存在 TaskController/SQLite/Docker/Memory，实际对应模块已存在；依赖原文称 jsonschema/PyYAML 尚未接入，pyproject 已登记。
- 根因：开发完成后早期设计状态未标明历史时点。
- 修复：当前架构补充实际调用和数据流，目标架构与 PLANS 标明设计时点，依赖列表同步 pyproject。其他规格/ADR 的“未来/未实现”属于尚待逐份核对的历史叙述，不能视为已经全部更新。
- 验证：对照实际模块、CLI 与 pyproject，执行工程文档链接检查及 diff 检查。

## 未计作代码缺陷的发布缺口

真实模型效果未测、公开评测 CLI 仅支持 scripted；现有未跟踪 model_factory 草稿不纳入本轮修复/公开包。全量类型检查、压力测试、所有核心文档全文复核仍未完成。详见 RELEASE_READINESS 和 NEXT_STEPS，不用这些缺口人为增加缺陷数。

## AUD-003 / P3 / 已修复，相关测试通过

- 位置：scripts/check_engineering.py 的文档链接检查（public_link_exists）。
- 复现：将完整公开仓库快照放在任意 `.local/public` 父路径下运行工程检查，所有正常相对文档链接被报 invalid public link。
- 根因：原逻辑在绝对路径所有 components 中查 `.local`，混淆宿主父目录与仓库内私有内容。
- 修复：先验证链接位于仓库根内，再仅检查相对仓库路径的 `.local` components；保留存在性检查，resolve 后的逃逸仍拒绝。
- 验证：tests/test_audit_public_links.py 正向覆盖父目录为 `.local`，负向覆盖仓库内私有目录、越界及缺失链接。与配置回归组合4 passed；原工作区工程检查64文档/117链接无问题，Ruff通过。

三项修复的最终源码516edb6通过CI47073537419全部16作业；新增4个用例已在完整矩阵执行。历史设计正文及全项目审阅覆盖限制仍按AUDIT_REPORT披露，不把CI绿色当作所有潜在缺陷已排除。


## AUD-004 / P3 / 本轮修复：功能矩阵历史状态误导

final_feature_matrix.md首段和标题把2026-11-29“未实现”描述作当前状态；已将该表明确标为历史差距，链接唯一队列与用户指南。保留原设计/候选记录，不伪改历史能力。工程链接与diff复验。

## AUD-005 / P3工程欠账 / 未修复：完整类型诊断不通过

项目无既定mypy/pyright标准；本轮仅在项目.venv安装mypy 2.4.1，未改全局设置/依赖标准。实际命令 `python -m mypy --check-untyped-defs mendtrace`；公开124文件139 errors/43 files，原工作区125文件也是139条，非草稿导致。

分类：arg-type29、union-attr21、var-annotated19、assignment17、attr-defined14、override13、misc12、import-untyped5、call-arg2、index2、import-not-found2、operator2、return-value1。部分为运行时归一化和duck typing与静态声明不匹配，部分为Optional/本地变量类型收窄欠账，需逐项判断。尚未确认为新增P0/P1运行缺陷；不把Ruff通过当类型通过。不新增宽泛ignore/Any，不为本轮操作准备大规模重构。发布前若要声明类型安全，此项仍阻塞该声明。

## 本轮体验资源试运行中的修正

初版用户手册从主仓库运行外部pytest，触发src导入失败；改为Push-Location到source/checkout再运行。初版夹具运行pytest后产生未跟踪__pycache__，后续新task被dirty拒绝；生成器现创建并提交仅忽略缓存的.gitignore，保留真实业务改动的dirty拒绝。强化原3项夹具测试：实际复现已知失败后仍可新建task。以上是本轮新增资源问题，原产品核心源码未改，失败证据保留本地。

中文任务Prompt加入后，新增测试原先未显式指定read_text编码，在Windows本机GBK默认下2项失败；已显式UTF-8读取，并在手册设置进程级PYTHONUTF8，不修改全局环境。旧失败日志保留，复验见TEST_VERIFICATION。


## AUD-006 / P2协议兼容 / 最小修正，真实服务仍待人工

核对DeepSeek现行官方Thinking Mode协议：携带tools的后续请求必须回传reasoning_content，否则官方规定400。受控SingleAttemptModel/BudgetedModelClient按已有隐私边界剥离推理，且run无思考开关；当前DeepSeek默认思考模式，因而仅改Base URL/模型名不足以支持多轮工具使用。此结论来自源码与协议，不伪称真实400复现。

最小修正：Config/ControlledConfig增加可选thinking_mode与MENDTRACE_THINKING_MODE，仅支持显式disabled；chat与task run传递到请求extra_body.thinking.type=disabled。不打开推理持久化，不允许任意extra_body，不改变默认请求、预算、重试和安全边界。默认OpenAI兼容服务不多发供应商参数，DeepSeek示例显式关闭思考。Mock覆盖两个后端/default与disabled及配置校验；真实服务仍未调用，验收待本人。来源与完整配置在用户指南02。
