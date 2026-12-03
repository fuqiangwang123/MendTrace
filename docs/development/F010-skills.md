# F010 原生Skills：实现、验收与学习记录

## F010.1元数据与安全解析

复用既有本地设计草稿，正式产品新增skills/models.py、frontmatter.py和最小包入口；开发用.agents不属于产品运行时。
依赖固定本机已安装并读回的PyYAML6.0.4；不改变全局环境。解析先限制128KiB文件、16KiB头、256个token，再拒绝标签/别名/锚点/非标量/重复字段，仅接收name和description字符串；正文作为独立返回值，不代表已注入或执行。
SkillMetadata/SkillContent为冻结数据，来源/限定名/path/hash与untrusted_guidance信任状态明确；正文资源、登记根/重名处理、CLI、预算和评测还属于后续子任务。
确定性软件16项通过，含中文literal description、非法对象标签/复杂别名/深结构、重复/未知字段、空描述、无效UTF8/NUL和大小限制；最初缺模块收集失败保留。没有调用模型、运行脚本或提升权限。

## F010.2：显式来源及受限发现

只接收调用方明确登记的user/project根，不扫描目标仓库、用户主目录或开发.agents默认位置。按来源和文件排序得到来源限定名称；最多256个根目录项，链接/硬链接/越界/非普通文件/过大输入拒绝。为计算文件hash会在大小上限内读取全文，但只生成元数据视图，不声称发现阶段物理上完全不读正文。打开前stat与描述符fstat匹配，读取后再次检查根和路径；这不是OS沙箱，正文仍只是不可信指导。24项真实文件/描述符/Windows junction边界用例通过，未删除断言。

## F010.3：名称、冲突与候选

SkillRegistry只复用discover_skills的元数据，不缓存或注入正文。user:name与project:name均保留；同源重复即错误，无限定名存在多个候选则报ambiguous。按关键词交集降序、qualified_name字典序打破平局，明示project/user字典序不是权限或信任优先级；没有后台自动激活。查询最多8192字符、1—20个候选，非法名称/查询类型和布尔数量拒绝。36项相关软件测试覆盖明确正/负路径，不调用模型。

## F010.4：显式加载与CLI

`mendtrace skills --user-root <登记根> list [--query <词>]`只显示元数据；`... show user:name [--expected-hash <64位hash>]`显式读取正文并返回版本。加载API必须提供预期raw hash；CLI未指定历史hash时是本次明确请求当前版本，不是旧选择自动升级。资源路径与资源hash单独传入load_resource，并拒绝敏感控制路径/链接/大小/无效UTF8。注册表只委托统一loader；所有结果保持untrusted_guidance，execution_started=false，绝不运行同目录脚本。Task预算与事件尚待F010.5。41项软件测试包括真正python -m入口、篡改、越界和不执行脚本标记；CLI返回整数，避免dict进入sys.exit造成假失败。

## F010.5：冻结选择、共享预算和SQLite审计

来源限定名加原文件hash通过canonical JSON生成skill-<sha256>引用；skills list公开reference_id，先把所选ID写入TaskSpec.skill_refs，再创建冻结任务。task run显式传--skill user:name@hash及--skill-user-root；不可运行时补改冻结输入。未选择不加载、不注入，路径不是权限凭据。
SkillContextProvider复用注册/加载器，对照handle.input_hash及全部skill_refs，正文与显示标签均脱敏，产生可被裁剪的user-role ContextAddition；模型仍走原Agent/BudgetedModelClient/ToolDispatcher。它不执行脚本，不扩展写入白名单或Plan权限。
SQLite短事务复核版本后写context.skill_loaded：限定来源、相对路径、原文件/正文/脱敏正文hash、冻结输入hash；不存原始正文。loaded不等于实际注入。Agent完成共享ContextAssembler组装后写context.assembled，明确保留/丢弃来源和估算tokens；其语义仅prepared request，不冒充模型已接收。审计写入失败阻止最终请求。新事件沿用既有TEXT事件表，不改DDL或历史migration checksum。
真实SQLite/worktree集成8项通过（26.08秒）；扩大上下文/预算故障/事件/CLI35项通过（54.46秒）。测试覆盖未选正文、预算丢弃、篡改、引用不符、DB失败0模型调用、恶意指导写保护路径被denied、正文和标签脱敏。标签合成canary先RED失败，再补标签脱敏，原失败保留。离线脚本模型不代表真实推理能力，也没有API费用。
手动调试可在provider.__call__核验输入hash、Agent._full_messages观察dropped_sources、ToolDispatcher权限判断和EventSink事务处设置断点。面试：为什么hash引用不能赋权？hash只冻结内容和可复现选择；授权仍由冻结任务/策略/审批决定。为什么分两种审计事件？加载只说明读取，预算可能丢弃，不能将加载计为注入。


## 真实架构与调用链

```mermaid
flowchart LR
    A[显式user/project根] --> B[受限发现与元数据]
    B --> C[用户明确选择限定名称和hash]
    C --> D[明确选择的元数据版本]
    D --> E[冻结TaskSpec.skill_refs]
    E --> F[SkillContextProvider脱敏与加载审计]
    F --> G[原ContextAssembler共享预算]
    G --> H[保留或丢弃来源审计]
    H --> I[原Agent和预算模型客户端]
    I --> J[原Dispatcher策略审批]
    J --> K[Docker和独立Verifier]
```

输入包括登记目录、SKILL.md原字节、明确选择、冻结任务和已有模型预算。输出为元数据/正文、可选ContextAddition以及SQLite可导出的来源事件；不是可执行插件。产品skills包与开发.agents/skills无共享扫描入口。新增模块不建立第二Agent Loop、数据库或审批系统。

核心函数可从[discovery.py](../../mendtrace/skills/discovery.py)的read_bounded开始：先限定根和常规单链接文件，打开后比对文件描述符身份，再受限读取并重查路径；[frontmatter.py](../../mendtrace/skills/frontmatter.py)只解析小型平面字符串映射。注册表负责来源消歧与候选，loader负责版本和资源。provider必须同时匹配冻结引用和input_hash，不能在任务已创建后悄悄添加新规程。预算和权限继续由既有F006/F004负责。

Python知识：frozen dataclass表达不可变元数据，但不使外部文件不可变，所以需要重新读hash；Path.is_relative_to是词法边界，必须配合路径链接检查和描述符身份检查；yaml.SafeLoader阻止对象构造，输入大小、token和结构限制仍需单独实现；SQLite事务只包版本复核和事件写入，避免把文件读取放入长期事务。

## 离线手动体验

先在自己明确登记的目录创建diagnose/SKILL.md，仅有name与description头及Markdown正文，然后：

```powershell
.venv\Scripts\python.exe -m mendtrace skills --user-root <登记根> list
.venv\Scripts\python.exe -m mendtrace skills --user-root <登记根> show user:diagnose --expected-hash <list返回的content_hash>
.venv\Scripts\python.exe -m mendtrace eval run --admission <既有冻结准入JSON> --output <全新baseline目录>
.venv\Scripts\python.exe -m mendtrace eval run --admission <同一准入JSON> --output <全新enhanced目录> --skill-user-root <登记根> --skill user:diagnose@<原文件hash>
.venv\Scripts\python.exe -m mendtrace eval compare <baseline目录> <enhanced目录>
```

受控task run沿用原profiles/verification/script/approval参数，并添加相同--skill、--skill-user-root。先将list返回的reference_id写入建任务时的TaskSpec.skill_refs；列表顺序需与provider按qualified_name排序后的选择一致。已有冻结任务不做原地升级；变更必须显式创建新版本/任务走已有机制。没有根参数时不会扫描主目录或目标仓库，list会明确拒绝没有来源登记。

## 面试问答与独立练习

1. Skills和工具有什么区别？Skills是可能恶意的文本指导；工具才执行动作，且仍须通过冻结任务和审批策略，不能以文档内容赋权。
2. 为什么有user:name和project:name？二者可能同名；保留来源并拒绝歧义，按字典序展示不代表信任或覆盖优先级。
3. 渐进披露是否意味着发现时不读文件？当前为计算原文件hash会受限读取全文，只返回元数据；未选择正文不会进入模型。不要把逻辑披露和物理I/O混为一谈。
4. 为什么不能说加Skill提升修复率？脚本包含标准答案，协议对照只能证明来源/预算/审计和验证链路可运行；真实模型效果需另行授权、相同输入和足够实验，当前未测。
5. 资源文件如何处理？load_resource要求显式相对路径、Skill版本hash和资源独立hash，限制64KiB并拒绝敏感/控制路径；不会自动跟随Markdown链接或执行脚本。

独立练习：建两个来源的同名规程，验证无限定名报错；固定旧hash后修改正文，验证show拒绝；把超长正文接入小窗口，确认context.skill_loaded仍有记录而context.assembled显示dropped，保护路径写入仍denied。断点可设在Registry.resolve、provider.__call__、ContextAssembler.build和Agent._full_messages。


## F010.6：固定任务无/有Skill对照

评测prepare_case_task新增可选skill_refs，在prepare_workspace冻结之前写入TaskSpec；默认空元组保持原无增强路径。EvaluationRunner只复用已有context_factory，provider的frozen_refs先写入新试验任务，不修改原准入、原始仓库或已有冻结任务。eval run添加显式Skill根与name@hash，缺选择则拒绝；原scripted-only模型限制保留。

同一实际源码指纹、Python/platform、已冻结8题准入、脚本答案、预算、镜像和有序分母下重新执行两组真实Agent→Docker→Verifier：无Skill8/8、有Skill8/8；各16请求/24动作、0工具失败，逐题耗时合计159.97秒和155.13秒。差值0，Token和费用null；这不是模型能力提升或性能优势结论。两组全部独立报告再验无问题，有Skill每题导出匹配的loaded与assembled来源事件。原工作树未使用的model_factory草稿包含在两组相同引擎指纹，未导入/调用或提交；接受候选排除该未归属草稿，不拿后续提交SHA替代原始指纹。

转发冻结引用测试先RED失败（prepare_case_task未收到refs），后GREEN；扩大评测CLI/runner/对照16项通过，增加加载事件插入后故障回滚检查，旧事件逐字节未变且0模型调用。独立Docker smoke作为CI已有测试文件的新用例运行，保持原无增强/损坏报告测试，不降低断言。

## F010完整功能本地集中验收（2026-12-03）

六个子任务均已独立本地验收并实际提交：d9541b0、ce6fba5、76a3b0b、02a8492、a1017a7、6c7ab67。来源登记/名称/hash/只读资源/预算审计/对照均按真实实现复核，保留原MCP及chat路径。
官方scripts/verify.py --short-temp --demo真实通过：1337 passed、63 skipped、1 deselected（561.63秒），工程/Ruff/compileall/pip check/离线demo全部0。63项跳过包含默认不启用Docker及Windows平台限制，不算通过；本功能另真实运行8+8题Docker及新增Skill smoke1 passed41.70秒。HTTP故障夹具stderr诊断保留。
--short-temp是修复此前真实发现的Windows深路径测试工件问题：创建新的独立短TEMP并显式pytest basetemp，不改变检查项、断言或系统配置，不删除已有目录；独立测试证明父环境和已有用户标记未变，模型环境及PYTEST_ADDOPTS仍从子进程移除。默认模式兼容。旧F009深路径失败日志保留，不篡改成通过。
打包/Twine/分发边界通过；安装wheel109个Python源逐字节匹配，资源43 passed/1 skipped（14.66秒，原warning保留），新增安装后真实skills list/show/hash错误退出检查。仅向专用wheel环境补装缺失的固定PyYAML6.0.4，项目环境已存在，不重复安装全套依赖或调用模型API。
完整中文学习记录、代码/测试质量/安全审查完成，原许可证/来源保留；已核验Public origin/develop及六条待同步功能提交。尚需最终提交、完整待Push历史/公开快照敏感检查、普通Push、远端SHA及该SHA的CI；门禁保持REVIEW_REQUIRED，不能以本地通过提前宣称F010远端完成。
