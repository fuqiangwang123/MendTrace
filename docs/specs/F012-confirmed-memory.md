# F012 人工确认的长期Memory

状态：2026-12-03已实现并完成本地及远端集中验收；最终状态与证据见唯一任务队列及F012-memory开发笔记。优先级：P1。旧编号：F12。前置依赖：F003、F004、F005、F006、F008。

## 1. 功能编号及名称

F012。带来源/版本/失效/删除语义的仓库知识，不以Session摘要冒充长期事实。

## 2. 功能需求

候选需人工确认才能成为知识；跨会话显式召回；先仓库/版本/状态/TTL过滤再关键词排序；支持更新/禁用/到期清理/删除。


### 已批准的增量要求（2026-11-30）

补充PACK-F06：长期知识与会话摘要分离；查看/更新/禁用/到期/清理/删除可复核，仓库/版本隔离；propose后人工confirm不放宽。旧修订正文及索引删除，但不能承诺从历史备份抹除；无/有Memory对照固定输入和预算。

公共开发、Git和安全要求见 [workflow](../development/workflow.md)；逐条来源见 [需求映射](../development/requirement_mapping.md)。原第20–24节与上述补充均是验收要求；实现状态以任务索引和当前代码为准。

## 3. 实际工程问题

防止模型猜测自动积累、旧版本经验误用于新代码、同仓库Worktree记忆碎片，以及“删除”只隐藏但正文仍可检索。

## 4. 用户使用场景

验证通过后提出仓库测试约定，用户确认；新任务按相同repo和适用版本显式检索。失效或删除条目不注入上下文。

## 5. 原项目已有实现

`../../mendtrace/session.py`跨进程消息；context.py摘要/Todo提示。它们无独立知识生命周期，不能算完整原生长期Memory。

## 6. 当前实现不足

缺少来源证据、确认记录、版本/TTL、检索范围和修订删除；对话恢复无法保证旧结论正确。

## 7. 参考项目及具体源码

[OH memory/manager.py](https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/memory/manager.py) add/remove；[schema.py](https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/memory/schema.py)过期/元数据；[search.py](https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/memory/search.py) find_relevant_memories，MIT。不照搬绝对目录hash身份、自动提取或文件双真源。

## 8. 技术选型及替代方案

同SQLite数据库分Memory表+轻量关键词；替代向量库或Markdown双向同步。标准库优先，无embedding下载和独立服务。

## 9. 推荐方案与理由

显式propose→confirm→retrieve；默认仓库范围、精确Commit适用，扩大到仓库约定需用户明确确认。稳定repository_id来自登记表，不因Worktree目录变化分裂。

## 10. 新增文件

未来 `../../mendtrace/memory/models.py`、store.py、retrieval.py、confirmation.py；tests/unit/test_memory_filters.py、tests/integration/test_memory_lifecycle.py。

## 11. 修改原有文件

未来storage增memory_entries/revisions；repair_cli增memory命令；ContextAssembler接显式命中；Controller只提供验证证据引用。Session不成为Memory正文源。

## 12. 核心类、函数及接口

propose_memory(task_id,evidence_refs)->MemoryProposal；confirm_memory(proposal_id,confirmation)；search_memory(repository_id,version_scope,query)；update_memory/delete_memory。手工知识可提案，但明确人工来源，不假装来自已验证任务。

## 13. 主要数据结构

MemoryEntry(id,repository_id,scope,version_scope,status,expires_at,current_revision)；Revision(content/hash,source_task,evidence_refs,confirmed_at,revision)。候选/确认/禁用/过期/删除分开，正文SQLite为准，文件仅导出。

## 14. 完整调用流程

已verified任务证据或手工提案→展示内容/来源/范围→用户确认→事务保存→新任务显式查询→过滤repo/version/status/TTL/证据→确定性关键词排序→F006预算→注入并记录revision引用。候选不自动注入。

## 15. 与原模块关系

不改Loop；LLM只看到有来源片段；Context统一预算；工具策略不被Memory改变。原Session/摘要与长期知识独立，不自动把全部历史入库。

## 16. 新功能依赖

F003持久化、F004范围、F005来源工件、F006预算、F008 verified事实。纯存储可先单测；来源任务自动提案须真实验证链完成。效果对照依赖F009。

## 17. 实现步骤及独立子任务

F012.1表/修订；.2提案/确认；.3版本/TTL过滤；.4关键词显式检索；.5更新/禁用/删除清理；.6来源和上下文集成；.7无Memory对照。无自动永久写入。

## 18. 异常与边界

证据缺失/版本不匹配/到期/未确认不自动召回；重复提案提示；并发修订用version检查。删除正文及检索索引，审计仅留非内容标记；导出和备份需另外清理，不能承诺被删除内容从所有历史备份消失。

## 19. 权限与安全

默认不跨仓库，确认范围明确；内容可含提示注入，不能授权工具/改变验证；不存Key/完整环境。删除后旧修订正文也清除，不在日志再复制。

## 20. 单元测试

候选不检索、人工确认、精确版本/仓库过滤、TTL边界、修订冲突、禁用/删除、确定性排序、缺证据处理。

## 21. 集成测试

已验证任务→提案确认→重启→同仓库另一Worktree召回；不同仓库/Commit拒绝；删除后正文和索引不可检索，导出标记来源修订。

## 22. 回归测试

不启Memory时原Session恢复保持；过期知识不影响测试判定；DB升级后任务和Memory分表可用。

## 23. 手动体验

实现后 `mendtrace memory propose <task-id>`，人工检查后memory confirm；memory search/update/delete；新任务显式--memory引用。当前命令未实现，不创建真实知识数据。

## 24. 可执行验收标准

- F012-A1：未确认条目不成为长期知识，无自动永久写入。
- F012-A2：仓库/版本/TTL/状态过滤生效，同仓库Worktree身份一致。
- F012-A3：每次使用可追溯来源/revision；删除清除正文和索引。
- F012-A4：Memory不扩权、不替代验证，共享预算且无增强对照保留。

## 25. 重要技术知识

知识生命周期、数据来源、修订、TTL、适用版本、删除语义和记忆污染。

## 26. 设计取舍与解释

能解释长期Memory与聊天历史的区别，为什么先人工确认，以及如何处理过期、跨版本和删除。
