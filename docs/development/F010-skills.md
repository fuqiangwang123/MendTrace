# F010 原生Skills：实现、验收与学习记录

> 分模块历史实现记录：数值绑定文中原提交；当前集成验证见[工程验证](../audit/TEST_VERIFICATION.md)。历史 main 状态不表示当前远端状态。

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
