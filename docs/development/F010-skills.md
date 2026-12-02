# F010 原生Skills（开发中）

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
