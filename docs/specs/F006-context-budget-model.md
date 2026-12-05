# F006 上下文预算、任务事实与模型恢复

状态：完整功能验收通过，远端 CI 46808278597 全15项成功；唯一队列门禁COMPLETED。优先级：P0。旧编号：F07。前置依赖：F001、F003、F005。实际实现与学习见 [验收记录](../development/F006-context-budget.md)。

## 1. 功能编号及名称

F006。所有模型请求共享预算，压缩后保留权威任务事实，错误恢复有界。

## 2. 功能需求

计入System/Schema/历史/附件与输出预留；摘要、重试、fallback均记尝试。真实调用默认禁用，价格或usage未知保持null/unknown。


### 已批准的增量要求（2026-11-30）

补充PACK-F03/F06/F09：流式空片段/重复或不完整参数/EOF/取消；认证和无效请求不重试，限流尊重Retry-After并有限退避/抖动；所有重试含SDK尝试计预算。摘要失败、重复压缩、工具配对、完整System/Schema输入和输出余量均验收；对照同时报告规模与事实/任务正确性，不仅token下降。

公共开发、Git和安全要求见 [workflow](../development/workflow.md)；逐条来源见 [需求映射](../development/requirement_mapping.md)。原第20–24节与上述补充均是验收要求；实现状态以任务索引和当前代码为准。

## 3. 实际工程问题

避免只限制Loop轮数却被摘要/SDK重试绕过；避免压缩丢授权；避免失败请求漏账或未知价格记成零。

## 4. 用户使用场景

长任务工具输出触发摘要，摘要也消耗任务预算；压缩后仍知道固定Commit和不可改测试；额度不足直接stopped，不额外请求总结。

## 5. 原项目已有实现

`../../mendtrace/context.py`三层压缩/工具配对；llm.py usage/费用/重试/fallback；agent.py轮数上限、Todo重注入。

## 6. 当前实现不足

估算未统一覆盖全部请求；费用依赖模型价格；多层重试可能叠加；消息摘要不能作为授权真源；原reset不代表预算归零。

## 7. 参考项目及具体源码

[mini DefaultAgent](https://github.com/SWE-agent/mini-swe-agent/blob/04d809ceab9df28f9adaed044884180159172930/src/minisweagent/agents/default.py)的query/step限制；[OH compact](https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/services/compact/__init__.py)；[OH CostTracker](https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/engine/cost_tracker.py)，均MIT。借鉴预算与分层，不照搬大Runtime。

## 8. 技术选型及替代方案

保留LLM/LiteLLM，加最小ModelClient Protocol、dataclass BudgetLimits。使用原估算器并记录误差；替代全供应商路由或默认引入专用tokenizer，当前不增加依赖。

## 9. 推荐方案与理由

BudgetManager包住每个真实网络尝试，SDK隐式重试关闭或由同层计入。TaskFacts从DB重建，不交模型决定；原压缩器继续管理会话。配置优先可信来源，不加载目标.env。

## 10. 新增文件

未来 `../../mendtrace/runtime/budget.py`；contextual/facts.py、assembly.py；models/protocol.py；tests/unit/test_budget.py、tests/integration/test_budget_context.py。

## 11. 修改原有文件

未来llm.py网络尝试/超时/usage，context.py摘要入口，agent.py生命周期接入，config.py受控配置加载；storage增llm_attempts/budget_usage。不替换原Loop。

## 12. 核心类、函数及接口

ModelClient.chat与原回调兼容；BudgetManager.reserve/record/release；ContextAssembler.build(task,messages,additions)；TaskFactsProvider.snapshot(task_id)。每请求带purpose=reasoning/summary/fallback等元数据。

## 13. 主要数据结构

BudgetLimits(max_requests,max_total_tokens,max_rounds,max_output_tokens,request_timeout,task_timeout,max_cost?)；模型能力(context_window,tool_calling,usage_available)；Attempt包含模型/开始结束/输入输出usage/unknown原因/费用null。Fact含来源和工件，不存凭据。

## 14. 完整调用流程

权威事实→System/Schema/历史/增强装配→必需事实+输出预留→裁可选信息→必要时预算内摘要→预留尝试→发请求→按实际usage结算/未知标记→重试/停止。每次重试重新检查预算，不只检查外层。

## 15. 与原模块关系

LLM仍产生LLMResponse；Context仍保消息配对；Tools输出预览+引用；Skills/Map/Memory受共同配额。原原生usage是输入来源，不当作完整账单。

## 16. 新功能依赖

F001契约、F003事实存储、F005尝试证据。可与F007独立开发；F008使用停止原因，F010—F012提供可选上下文，F009比较预算/保真度。

## 17. 实现步骤及独立子任务

F006.1能力与limits；.2尝试计账；.3摘要同预算入口；.4Facts重注入与裁剪；.5有界重试/fallback；.6故障评测。真实API实验不作为开发默认步骤。

## 18. 异常与边界

上下文不足以容纳必需事实则停止；usage缺失单列unknown；流中断/超时可未知收费；429/连接错误有界重试；坏参数回F001。模型取消受SDK关闭与请求超时限制，不承诺瞬时杀线程。

## 19. 权限与安全

真实调用需--allow-api及有限预算，不设用户付费额度。要求金额约束却无可信价格则阻止。Token估算不是精确账单硬限；API Key只控制面，配置repr脱敏。

## 20. 单元测试

预留/释放/结算、输出空间、Schema计入、unknown不归零、摘要也扣请求、必需事实不丢、价格缺失阻止金额约束模式。

## 21. 集成测试

Fake模型制造长消息、429、断流、fallback与摘要，所有尝试记录和预算一致；事实经多轮压缩保持Commit/授权/验证引用。

## 22. 回归测试

原压缩工具消息配对、LLM流式解析、fallback与未知费用语义保留。未启用新受控模式的chat兼容。

## 23. 手动体验

实现后用脚本模型配置低请求额度，观察task show停止原因和export中的尝试；不需真实Key。真实模型验证由用户另给预算。

## 24. 可执行验收标准

- F006-A1：摘要/重试/fallback无预算旁路，每实际尝试可追溯。
- F006-A2：压缩后固定Commit/授权/验证事实来自数据库且完整。
- F006-A3：未知usage/费用不伪记0，耗尽后无额外API。
- F006-A4：默认离线；超长必需上下文停止，不削授权继续。

## 25. 重要技术知识

上下文装配、Token估算、usage记账、重试放大、事实/摘要分离与降级。

## 26. 设计取舍与解释

能解释长任务为什么要约束全请求，如何处理失败请求费用未知，以及为什么压缩器不能改变任务授权。
