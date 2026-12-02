# F010 原生Skills（开发中）

## F010.1元数据与安全解析

复用既有本地设计草稿，正式产品新增skills/models.py、frontmatter.py和最小包入口；开发用.agents不属于产品运行时。
依赖固定本机已安装并读回的PyYAML6.0.4；不改变全局环境。解析先限制128KiB文件、16KiB头、256个token，再拒绝标签/别名/锚点/非标量/重复字段，仅接收name和description字符串；正文作为独立返回值，不代表已注入或执行。
SkillMetadata/SkillContent为冻结数据，来源/限定名/path/hash与untrusted_guidance信任状态明确；正文资源、登记根/重名处理、CLI、预算和评测还属于后续子任务。
确定性软件16项通过，含中文literal description、非法对象标签/复杂别名/深结构、重复/未知字段、空描述、无效UTF8/NUL和大小限制；最初缺模块收集失败保留。没有调用模型、运行脚本或提升权限。
