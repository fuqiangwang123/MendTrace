# F004 统一工具分发、路径策略与审批

状态：F004.1—.6及完整功能门禁COMPLETED，真实验收证据见唯一任务队列。优先级：P0。旧编号：F03。前置依赖：F001、F002、F003。

## 1. 功能编号及名称

F004。统一受控模式的参数、路径、Plan、授权和扩展信任边界。

## 2. 功能需求

所有受控动作经过同一分发入口；批准仅在任务、参数、路径和策略版本范围生效，不能覆盖强制拒绝。未登记Hook/MCP不装配。


### 已批准的增量要求（2026-11-30）

补充PACK-F04/F08：覆盖junction/UNC/大小写/链接及执行前变化；登记工具能力与唯一名称，审批不能批准强制拒绝；受信任MCP最小环境转发、名称冲突、schema/timeout/关闭及本地fake测试。仅显式可信服务器可装配，不默认开启受控MCP、不重写现有协议。

公共开发、Git和安全要求见 [workflow](../development/workflow.md)；逐条来源见 [需求映射](../development/requirement_mapping.md)。原第20–24节与上述补充均是验收要求；实现状态以任务索引和当前代码为准。

## 3. 实际工程问题

防止工具名许可变成任意文件访问；防止Pre Hook、批量工具或扩展绕过审批、Plan和受保护测试规则。

## 4. 用户使用场景

允许修改src/a.py不等于允许改tests/test_a.py；之前批准的参数变更需重新决策；Plan下即使有任务预授权也不能修改。

## 5. 原项目已有实现

`../../mendtrace/permissions.py`工具名审批；agent.py的_permit保留Plan优先；hooks.py的Pre/Post；mcp.py/mcp_http.py的协议适配。

## 6. 当前实现不足

Path.resolve不是授权；Pre Hook可能早于普通批准执行；持久工具级允许不绑定任务范围；扩展readOnlyHint不能证明没有副作用。

## 7. 参考项目及具体源码

[OH PermissionChecker.evaluate](https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/permissions/checker.py)，MIT。借鉴路径/参数规则和结构化决策，不照搬会弱化本项目Plan的允许名单优先行为。

## 8. 技术选型及替代方案

小型Python策略类+可信JSON配置；替代OPA/复杂规则DSL。当前单机工具范围用显式决策更易审计，v1不引入新策略服务。

## 9. 推荐方案与理由

Dispatcher统一控制路径；规则固定优先级。受控第一版顺序执行，避免并行审批和写入竞争；通用chat保留原线程池与交互许可。

## 10. 新增文件

未来 `../../mendtrace/runtime/dispatcher.py`；policy/engine.py、paths.py、approvals.py、extensions.py；tests/unit/test_policy_paths.py、tests/integration/test_dispatch_policy.py。

## 11. 修改原有文件

未来agent.py单/多调用均接入dispatcher；受控时不再额外跑原_pre_hooks/_permit，避免双路径。permissions/hooks/MCP通过兼容适配供chat，不从目标仓库自动加载执行配置。

## 12. 核心类、函数及接口

PolicyEngine.evaluate(operation,context)->PolicyDecision；ApprovalService.request(decision)->ApprovalDecision；ToolDispatcher.dispatch(tc,context)->ToolResult。Hook若提出新操作须重新分发，不能改已批准参数。

## 13. 主要数据结构

PolicyDecision(effect allow/deny/ask,reason_code,normalized_operation,policy_version,required_scope)；审批绑定task/version/tool/args_hash/path_scope/policy_version；Operation包含资源路径、读写能力、登记命令ID。

## 14. 完整调用流程

解析/Schema→工具能力与任务状态→Plan/保护路径/强制限制→审批→已信任扩展检查→后端执行→结果/审计。拒绝在副作用前返回denied；审批不能覆盖deny。持久预授权不能沿用跨任务全局允许。

## 15. 与原模块关系

Agent只调用统一边界；Tools声明能力，不能自行决定扩权；LLM文本/Skill/Memory均无授权能力；Context提供器的读文件也受范围控制。

## 16. 新功能依赖

F001契约、F002路径范围、F003审批存储；F005补持久审计、F007补系统层挂载限制。纯策略可先测，完整执行边界须F007后验证。

## 17. 实现步骤及独立子任务

F004.1规范化路径/操作；.2决策优先级；.3审批绑定/失效；.4统一Agent入口；.5扩展信任装配；.6负向集成。未知工具默认拒绝。

## 18. 异常与边界

覆盖../绝对路径/盘符/UNC/大小写/链接/不存在路径/执行前替换；路径校验后仍靠F007只读挂载防TOCTOU。无终端且需审批则blocked，不隐式yes；审批超时/取消可追踪。

## 19. 权限与安全

deny优先于批准；保护Git元数据、env、测试、runner和配置。受控v1不启动未登记MCP服务器或Hook。受信任外部扩展也需明确权限说明，不能暗称所有MCP受容器隔离。

## 20. 单元测试

路径表驱动、审批hash变化失效、任务切换、Plan+预授权、未知能力、受保护交集；断言拒绝时backend调用0次。

## 21. 集成测试

脚本模型单/多tool_calls、批量含拒绝项、Hook尝试修改参数、未知MCP；全部经dispatcher且未获许可无副作用。F007后增加挂载防绕行。

## 22. 回归测试

chat原y/a/n、Plan优先、Hook exit2语义保持；受控新路径不重复执行Hook；工具消息拒绝结果仍配对。

## 23. 手动体验

实现后临时任务编辑允许文件，再试测试/越界文件；开启Plan后重试合法写入。查看task export中的reason_code和审批范围，不运行不可信宿主命令。

## 24. 可执行验收标准

- F004-A1：所有受控工具路径均进入同一分发入口。
- F004-A2：Plan/保护路径拒绝不能被yes、预授权、Hook覆盖。
- F004-A3：参数/任务/策略变化使旧批准失效，拒绝无副作用。
- F004-A4：未知MCP/Hook不执行，负向路径矩阵通过。

## 25. 重要技术知识

授权作用域、策略优先级、信任边界、路径规范化和TOCTOU。

## 26. 设计取舍与解释

能讲清“用户同意工具”为什么不等于任意资源授权，以及工具/扩展统一入口如何防绕行。
