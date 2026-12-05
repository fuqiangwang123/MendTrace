# F010 精简原生Skills与渐进披露

状态：阶段七已确认设计，产品已实现；本轮集中验收与远端门禁以唯一queue为准。优先级：P1。旧编号：F10。前置依赖：F004、F005、F006。

## 1. 功能编号及名称

F010。原生SKILL.md发现、显式加载、版本记录和预算内注入，不做插件市场。

## 2. 功能需求

列出用户/明确登记项目来源的元数据；用户选择后再加载正文。关键词只提示候选，不自动运行脚本或扩工具权限。


### 已批准的增量要求（2026-11-30）

补充PACK-F08：metadata/正文/可选资源按需分离；来源优先级必须透明、重名消歧、路径/hash/长度限制；只加载被显式选择内容，恶意指令不得扩权。开发用.agents/skills不算产品原生Skills；本地夹具检验，不下载未知server或自动跑脚本。

公共开发、Git和安全要求见 [workflow](../development/workflow.md)；逐条来源见 [需求映射](../development/requirement_mapping.md)。原第20–24节与上述补充均是验收要求；实现状态以任务索引和当前代码为准。

## 3. 实际工程问题

重复提示规程不便管理，全部文档注入浪费上下文，仓库规程可能有提示注入和来源冲突。

## 4. 用户使用场景

用户为任务显式选择“定位pytest失败”规程，未选正文不进入LLM；同名用户/项目Skill显示来源要求消歧。

## 5. 原项目已有实现

`../../mendtrace/prompt.py`提示构造；mcp.py有Prompt支持。未见完整原生SKILL.md发现/注册/加载链路。

## 6. 当前实现不足

缺少来源、版本、元数据和正文分离；MCP Prompt不能当作原生Skill实现，更不能用加载文档代替权限控制。

## 7. 参考项目及具体源码

[OH loader.py](https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/skills/loader.py) load_skill_registry；[_frontmatter.py](https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/skills/_frontmatter.py) parse_skill_metadata；[skill_tool.py](https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/tools/skill_tool.py) SkillTool.execute；MIT。借鉴显式正文加载，不声称原发现完全不读全文。

## 8. 技术选型及替代方案

PyYAML安全解析Frontmatter+dataclass registry；替代自行解析YAML或引完整插件框架。正文Markdown原样存储，注入时带来源和hash。

## 9. 推荐方案与理由

只支持name/description等最少字段，安全加载并限制输入大小/结构；发现仅建立元数据视图，正文在调用时按hash加载。显式选择符合受控主线，透明关键词候选不使用额外模型调用。

## 10. 新增文件

未来 `../../mendtrace/skills/models.py`、frontmatter.py、discovery.py、registry.py、loader.py；tests/unit/test_skills.py、tests/integration/test_skill_context.py。

## 11. 修改原有文件

未来repair_cli增加skills list/show和任务--skill；ContextAssembler接可选正文；F005记录实际Skill hash；pyproject增加已核验PyYAML依赖。原参考源码不改。

## 12. 核心类、函数及接口

discover_skills(trusted_roots)->list[SkillMetadata]；Registry.resolve(qualified_name)；load_skill(name,expected_hash)->SkillContent；keyword_candidates(query,metadata)。不支持任意可执行Frontmatter。

## 13. 主要数据结构

SkillMetadata(name,description,qualified_name,source,path,content_hash,trust_state)；SkillContent(metadata,body,body_hash)。来源名称消歧，任务记录固定引用；元数据不携带授权令牌。

## 14. 完整调用流程

可信根登记→受限扫描→解析元数据→显示候选/冲突→用户选择→重新检查路径/hash→按需读正文→F006预算裁剪/拒绝→注入并记事件。文件变化使旧选择失效，不静默加载新版本。

## 15. 与原模块关系

不新增Loop或Tool执行权限；LLM看到规程内容，实际行动仍走F004/F007。原MCP提示保持独立，原Context压缩不获得修改Skill来源的权力。

## 16. 新功能依赖

F004读范围/信任，F005来源证据，F006上下文预算。解析单测可提前；任务集成需依赖通过；效果比较需F009，不预设提高修复率。

## 17. 实现步骤及独立子任务

F010.1元数据与安全解析；.2用户/项目两来源；.3命名冲突；.4显式CLI加载；.5预算与记录；.6固定任务无/有Skill对照。项目来源必须明确登记，不自动信任仓库脚本。

## 18. 异常与边界

坏YAML/同名/空description/链接越界/文件过大/深层或复杂别名/内容变化返回明确错误。yaml.safe_load不是资源限制，另行限制读取和结构。正文超预算明确未注入，不截掉必需任务事实。

## 19. 权限与安全

Skill只作不可信指导，不覆盖Plan、路径、验证和预算。正文提到脚本也不自动执行；路径走F004。用户来源不等于无条件可信。

## 20. 单元测试

合法/坏Frontmatter、重复名、恶意对象标签、过量输入、hash变更、符号链接越界、候选排序确定性。

## 21. 集成测试

脚本LLM输入检查：只有被选正文存在，来源/hash记录；提示要求改保护测试仍被策略拦截；预算不足有未加载原因。

## 22. 回归测试

未启用Skills时原消息/预算行为保持；MCP Prompt及原chat不被新扫描自动执行。

## 23. 手动体验

实现后 `mendtrace skills list`、`mendtrace skills show <来源限定名称>`；任务 `--skill <名称>` 显式选择，查看export实际引用。实际命令要求显式登记来源、限定名称与原文件hash，详见F010学习文档。

## 24. 可执行验收标准

- F010-A1：未选正文不自动注入，同名不静默覆盖。
- F010-A2：来源/hash/信任状态可追溯，变化需重新确认。
- F010-A3：不能执行脚本或扩权，坏解析/越界/超限拒绝。
- F010-A4：共享预算生效，无增强对照可运行，收益未测不写提升。

## 25. 重要技术知识

Frontmatter、注册表、渐进上下文、安全解析、提示注入与权限分离。

## 26. 设计取舍与解释

解释Skills与工具/MCP的区别、渐进披露的收益边界和为什么安全YAML加载不能解决所有内容信任问题。
