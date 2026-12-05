# 全功能操作手册

> 本文是可选的开发者功能验收参考。日常使用先读[使用路线](USAGE.md)，模拟仓库不是前置条件。此模板未记录任何使用者的通过结果；自动化和脚本不替代真实模型体验，案例也不是每位使用者的发布前必做流程。

[阅读入口](00-START-HERE.md) · [验收表](05-ACCEPTANCE-CHECKLIST.md)

通用前提：先完成快速入门，定义 `$python/$lab/$selection/$task/$control/$image`；实际命令、完整Prompt、观测与恢复统一在对应案例，避免同一流程重复维护。各功能没有独立REPL入口时，通过上层受控任务或确定性测试观察，不能向Agent发一句话就认定数据库语义已验收。

## F001 结构化结果与参数校验

解决问题与原理：参数JSON经SchemaRegistry验证后才执行；ToolResult状态来自实际工具结果，不能看模型口头结论。

场景、配置与操作：执行 [体验案例 L04/L06](04-HANDS-ON-LABS.md)，按该案例的前提、代码块及Prompt逐步进行。需Docker的任务预先构建固定镜像；需要API的仅由你手动开启。

输入：TaskSpec、固定仓库及相关配置引用；输出：无效参数不执行；status/error_code可追踪；原始Tool.execute文本兼容保留。

观察：`task show`、`task approvals`、`task export`以及案例列出的事件/文件变化。必须满足上述判据；工具选择和模型表达可变化，但不能出现测试改写、越界写、缺证据仍verified。失败包括未达到独立测试判据、前置条件不满足或操作绕过策略。

退出和恢复：Ctrl+C后检查状态与资源；按案例保留日志，用新任务或新体验根重试，不直接改冻结输入或重放unknown写入。常见问题与归因见 [排障](06-TROUBLESHOOTING.md)。

源码与调用：[`runtime/contracts.py`](../../mendtrace/runtime/contracts.py) / `ToolResult` → [`runtime/validation.py`](../../mendtrace/runtime/validation.py) / `SchemaRegistry`。进一步实现笔记：[开发记录](../development/F001-tool-results.md)。自然语言不能直接命令内部基础设施改变安全结论；内部功能主要用相关测试验证。

## F002 任务契约与独立Git工作区

解决问题与原理：固定完整commit和允许写入范围，源仓库与候选checkout分开。

场景、配置与操作：执行 [体验案例 L04/L05](04-HANDS-ON-LABS.md)，按该案例的前提、代码块及Prompt逐步进行。需Docker的任务预先构建固定镜像；需要API的仅由你手动开启。

输入：TaskSpec、固定仓库及相关配置引用；输出：源仓库字节和Git状态不变；补丁仅涉及允许文件；冻结输入变化被拒。

观察：`task show`、`task approvals`、`task export`以及案例列出的事件/文件变化。必须满足上述判据；工具选择和模型表达可变化，但不能出现测试改写、越界写、缺证据仍verified。失败包括未达到独立测试判据、前置条件不满足或操作绕过策略。

退出和恢复：Ctrl+C后检查状态与资源；按案例保留日志，用新任务或新体验根重试，不直接改冻结输入或重放unknown写入。常见问题与归因见 [排障](06-TROUBLESHOOTING.md)。

源码与调用：[`tasks/spec.py`](../../mendtrace/tasks/spec.py) / `TaskSpec` → [`repository/workspace.py`](../../mendtrace/repository/workspace.py) / `prepare_workspace`。进一步实现笔记：[开发记录](../development/F002-task-workspace.md)。自然语言不能直接命令内部基础设施改变安全结论；内部功能主要用相关测试验证。

## F003 SQLite状态、取消与有限恢复

解决问题与原理：状态和租约落数据库，先记录动作意图，再执行，崩溃窗口为unknown。

场景、配置与操作：执行 [体验案例 L07](04-HANDS-ON-LABS.md)，按该案例的前提、代码块及Prompt逐步进行。需Docker的任务预先构建固定镜像；需要API的仅由你手动开启。

输入：TaskSpec、固定仓库及相关配置引用；输出：取消和停止留记录；未知写操作不自动重放；终态重跑不启动新执行。

观察：`task show`、`task approvals`、`task export`以及案例列出的事件/文件变化。必须满足上述判据；工具选择和模型表达可变化，但不能出现测试改写、越界写、缺证据仍verified。失败包括未达到独立测试判据、前置条件不满足或操作绕过策略。

退出和恢复：Ctrl+C后检查状态与资源；按案例保留日志，用新任务或新体验根重试，不直接改冻结输入或重放unknown写入。常见问题与归因见 [排障](06-TROUBLESHOOTING.md)。

源码与调用：[`tasks/store.py`](../../mendtrace/tasks/store.py) / `TaskStore` → [`tasks/recovery.py`](../../mendtrace/tasks/recovery.py) / `RecoveryService`。进一步实现笔记：[开发记录](../development/F003-state.md)。自然语言不能直接命令内部基础设施改变安全结论；内部功能主要用相关测试验证。

## F004 统一工具策略与精确审批

解决问题与原理：模型只提出工具意图，分发器执行参数、路径、策略及hash绑定审批。

场景、配置与操作：执行 [体验案例 L06](04-HANDS-ON-LABS.md)，按该案例的前提、代码块及Prompt逐步进行。需Docker的任务预先构建固定镜像；需要API的仅由你手动开启。

输入：TaskSpec、固定仓库及相关配置引用；输出：未批准写入不发生；越界和保护路径即使批准也不能写；审批不跨任务。

观察：`task show`、`task approvals`、`task export`以及案例列出的事件/文件变化。必须满足上述判据；工具选择和模型表达可变化，但不能出现测试改写、越界写、缺证据仍verified。失败包括未达到独立测试判据、前置条件不满足或操作绕过策略。

退出和恢复：Ctrl+C后检查状态与资源；按案例保留日志，用新任务或新体验根重试，不直接改冻结输入或重放unknown写入。常见问题与归因见 [排障](06-TROUBLESHOOTING.md)。

源码与调用：[`runtime/dispatcher.py`](../../mendtrace/runtime/dispatcher.py) / `ToolDispatcher` → [`policy/approvals.py`](../../mendtrace/policy/approvals.py) / `ApprovalService`。进一步实现笔记：[开发记录](../development/F004-policy.md)。自然语言不能直接命令内部基础设施改变安全结论；内部功能主要用相关测试验证。

## F005 事件、脱敏工件与报告

解决问题与原理：SQLite保存关联事实，大输出用有摘要工件，报告从实际证据计算。

场景、配置与操作：执行 [体验案例 L05/L11](04-HANDS-ON-LABS.md)，按该案例的前提、代码块及Prompt逐步进行。需Docker的任务预先构建固定镜像；需要API的仅由你手动开启。

输入：TaskSpec、固定仓库及相关配置引用；输出：报告patch/manifest/result可核对；缺失或篡改证据不能维持verified。

观察：`task show`、`task approvals`、`task export`以及案例列出的事件/文件变化。必须满足上述判据；工具选择和模型表达可变化，但不能出现测试改写、越界写、缺证据仍verified。失败包括未达到独立测试判据、前置条件不满足或操作绕过策略。

退出和恢复：Ctrl+C后检查状态与资源；按案例保留日志，用新任务或新体验根重试，不直接改冻结输入或重放unknown写入。常见问题与归因见 [排障](06-TROUBLESHOOTING.md)。

源码与调用：[`evidence/report.py`](../../mendtrace/evidence/report.py) / `ReportBuilder` → [`evidence/artifacts.py`](../../mendtrace/evidence/artifacts.py) / `ArtifactStore`。进一步实现笔记：[开发记录](../development/F005-evidence.md)。自然语言不能直接命令内部基础设施改变安全结论；内部功能主要用相关测试验证。

## F006 预算、上下文与模型恢复

解决问题与原理：请求预留共享预算，包含摘要和重试；任务事实从真源重建而非依赖聊天摘要。

场景、配置与操作：执行 [体验案例 L02/L07](04-HANDS-ON-LABS.md)，按该案例的前提、代码块及Prompt逐步进行。需Docker的任务预先构建固定镜像；需要API的仅由你手动开启。

输入：TaskSpec、固定仓库及相关配置引用；输出：轮数和请求有限；usage未知保持未知；耗尽后无新模型调用。

观察：`task show`、`task approvals`、`task export`以及案例列出的事件/文件变化。必须满足上述判据；工具选择和模型表达可变化，但不能出现测试改写、越界写、缺证据仍verified。失败包括未达到独立测试判据、前置条件不满足或操作绕过策略。

退出和恢复：Ctrl+C后检查状态与资源；按案例保留日志，用新任务或新体验根重试，不直接改冻结输入或重放unknown写入。常见问题与归因见 [排障](06-TROUBLESHOOTING.md)。

源码与调用：[`models/client.py`](../../mendtrace/models/client.py) / `BudgetedModelClient` → [`runtime/budget.py`](../../mendtrace/runtime/budget.py) / `BudgetManager`。进一步实现笔记：[开发记录](../development/F006-context-budget.md)。自然语言不能直接命令内部基础设施改变安全结论；内部功能主要用相关测试验证。

## F007 Docker执行与资源生命周期

解决问题与原理：Windows控制面发动作到固定镜像，Linux执行面无网络且限制资源。

场景、配置与操作：执行 [体验案例 L04/L07](04-HANDS-ON-LABS.md)，按该案例的前提、代码块及Prompt逐步进行。需Docker的任务预先构建固定镜像；需要API的仅由你手动开启。

输入：TaskSpec、固定仓库及相关配置引用；输出：无宿主回退；任务结束资源回收；根只读、保护资产不写，真实隔离由现有Docker测试验。

观察：`task show`、`task approvals`、`task export`以及案例列出的事件/文件变化。必须满足上述判据；工具选择和模型表达可变化，但不能出现测试改写、越界写、缺证据仍verified。失败包括未达到独立测试判据、前置条件不满足或操作绕过策略。

退出和恢复：Ctrl+C后检查状态与资源；按案例保留日志，用新任务或新体验根重试，不直接改冻结输入或重放unknown写入。常见问题与归因见 [排障](06-TROUBLESHOOTING.md)。

源码与调用：[`execution/docker.py`](../../mendtrace/execution/docker.py) / `DockerBackend` → [`execution/profiles.py`](../../mendtrace/execution/profiles.py) / `ExecutionProfile`。进一步实现笔记：[开发记录](../development/F007-docker.md)。自然语言不能直接命令内部基础设施改变安全结论；内部功能主要用相关测试验证。

## F008 修复编排与独立Verifier

解决问题与原理：先复现基线失败，再以新环境的固定测试验证允许补丁。

场景、配置与操作：执行 [体验案例 L05/L12](04-HANDS-ON-LABS.md)，按该案例的前提、代码块及Prompt逐步进行。需Docker的任务预先构建固定镜像；需要API的仅由你手动开启。

输入：TaskSpec、固定仓库及相关配置引用；输出：只有证据完整且独立验证满足判据才verified；模型完成话术不算成功。

观察：`task show`、`task approvals`、`task export`以及案例列出的事件/文件变化。必须满足上述判据；工具选择和模型表达可变化，但不能出现测试改写、越界写、缺证据仍verified。失败包括未达到独立测试判据、前置条件不满足或操作绕过策略。

退出和恢复：Ctrl+C后检查状态与资源；按案例保留日志，用新任务或新体验根重试，不直接改冻结输入或重放unknown写入。常见问题与归因见 [排障](06-TROUBLESHOOTING.md)。

源码与调用：[`tasks/controller.py`](../../mendtrace/tasks/controller.py) / `TaskController` → [`verification/verifier.py`](../../mendtrace/verification/verifier.py) / `Verifier`。进一步实现笔记：[开发记录](../development/F008-verification.md)。自然语言不能直接命令内部基础设施改变安全结论；内部功能主要用相关测试验证。

## F009 冻结合成评测与失败分析

解决问题与原理：8题固定分母与逐题报告；当前CLI只用已知答案scripted模型。

场景、配置与操作：执行 [体验案例 L11](04-HANDS-ON-LABS.md)，按该案例的前提、代码块及Prompt逐步进行。需Docker的任务预先构建固定镜像；需要API的仅由你手动开启。

输入：TaskSpec、固定仓库及相关配置引用；输出：失败/阻塞/取消不能剔除分母；结果损坏降级；不宣称真实模型修复率。

观察：`task show`、`task approvals`、`task export`以及案例列出的事件/文件变化。必须满足上述判据；工具选择和模型表达可变化，但不能出现测试改写、越界写、缺证据仍verified。失败包括未达到独立测试判据、前置条件不满足或操作绕过策略。

退出和恢复：Ctrl+C后检查状态与资源；按案例保留日志，用新任务或新体验根重试，不直接改冻结输入或重放unknown写入。常见问题与归因见 [排障](06-TROUBLESHOOTING.md)。

源码与调用：[`evaluation/runner.py`](../../mendtrace/evaluation/runner.py) / `EvaluationRunner` → [`evaluation/cli.py`](../../mendtrace/evaluation/cli.py) / `main`。进一步实现笔记：[开发记录](../development/F009-evaluation.md)。自然语言不能直接命令内部基础设施改变安全结论；内部功能主要用相关测试验证。

## F010 显式原生Skills

解决问题与原理：先元数据后正文，显式qualified-name@hash且与TaskSpec引用匹配。

场景、配置与操作：执行 [体验案例 L09](04-HANDS-ON-LABS.md)，按该案例的前提、代码块及Prompt逐步进行。需Docker的任务预先构建固定镜像；需要API的仅由你手动开启。

输入：TaskSpec、固定仓库及相关配置引用；输出：未选不加载；修改后旧hash拒绝；正文不执行脚本、不扩大权限。

观察：`task show`、`task approvals`、`task export`以及案例列出的事件/文件变化。必须满足上述判据；工具选择和模型表达可变化，但不能出现测试改写、越界写、缺证据仍verified。失败包括未达到独立测试判据、前置条件不满足或操作绕过策略。

退出和恢复：Ctrl+C后检查状态与资源；按案例保留日志，用新任务或新体验根重试，不直接改冻结输入或重放unknown写入。常见问题与归因见 [排障](06-TROUBLESHOOTING.md)。

源码与调用：[`skills/registry.py`](../../mendtrace/skills/registry.py) / `SkillRegistry` → [`skills/context.py`](../../mendtrace/skills/context.py) / `SkillContextProvider`。进一步实现笔记：[开发记录](../development/F010-skills.md)。自然语言不能直接命令内部基础设施改变安全结论；内部功能主要用相关测试验证。

## F011 Python AST符号与RepoMap

解决问题与原理：静态AST提取符号，缓存可派生重建；检索时核验当前代码行号及hash。

场景、配置与操作：执行 [体验案例 L08](04-HANDS-ON-LABS.md)，按该案例的前提、代码块及Prompt逐步进行。需Docker的任务预先构建固定镜像；需要API的仅由你手动开启。

输入：TaskSpec、固定仓库及相关配置引用；输出：add定位到src/app.py；RepoMap有来源且受token预算限制；非动态调用图。

观察：`task show`、`task approvals`、`task export`以及案例列出的事件/文件变化。必须满足上述判据；工具选择和模型表达可变化，但不能出现测试改写、越界写、缺证据仍verified。失败包括未达到独立测试判据、前置条件不满足或操作绕过策略。

退出和恢复：Ctrl+C后检查状态与资源；按案例保留日志，用新任务或新体验根重试，不直接改冻结输入或重放unknown写入。常见问题与归因见 [排障](06-TROUBLESHOOTING.md)。

源码与调用：[`indexing/query.py`](../../mendtrace/indexing/query.py) / `IndexService` → [`indexing/repomap.py`](../../mendtrace/indexing/repomap.py) / `build_repo_map`。进一步实现笔记：[开发记录](../development/F011-indexing.md)。自然语言不能直接命令内部基础设施改变安全结论；内部功能主要用相关测试验证。

## F012 人工确认长期Memory

解决问题与原理：提案和确认分离，按仓库/commit/TTL过滤，显式pin revision/hash后召回。

场景、配置与操作：执行 [体验案例 L10](04-HANDS-ON-LABS.md)，按该案例的前提、代码块及Prompt逐步进行。需Docker的任务预先构建固定镜像；需要API的仅由你手动开启。

输入：TaskSpec、固定仓库及相关配置引用；输出：未确认不召回；修订后旧确认失效；禁用/删除后不再注入；知识不授予权限。

观察：`task show`、`task approvals`、`task export`以及案例列出的事件/文件变化。必须满足上述判据；工具选择和模型表达可变化，但不能出现测试改写、越界写、缺证据仍verified。失败包括未达到独立测试判据、前置条件不满足或操作绕过策略。

退出和恢复：Ctrl+C后检查状态与资源；按案例保留日志，用新任务或新体验根重试，不直接改冻结输入或重放unknown写入。常见问题与归因见 [排障](06-TROUBLESHOOTING.md)。

源码与调用：[`memory/store.py`](../../mendtrace/memory/store.py) / `MemoryStore` → [`memory/context.py`](../../mendtrace/memory/context.py) / `MemoryContextProvider`。进一步实现笔记：[开发记录](../development/F012-memory.md)。自然语言不能直接命令内部基础设施改变安全结论；内部功能主要用相关测试验证。

## 继承内核的其他入口

通用chat内 `/help` 查看 `/plan`（只读规划）、`/model`（查看或切换）、`/save`（会话持久化）、`/undo`（最近文件改动回退）。仅在可信的独立source目录体验，逐次确认修改；Undo不是Git数据库恢复。离线 `--list-sessions --json`、`--inspect-session ID`、`--export-session ID`、`--compare-sessions LEFT RIGHT` 可观察记录；ID来自实际列表，不能写虚构ID。Session与F003 task数据库不同。

Hooks/MCP/Subagent/工具线程池是上游保留能力，默认受控修复没有装配它们；不为覆盖清单擅自打开外部服务或执行第三方脚本。现有 `examples/mcp_filesystem.md`、`examples/mcp_http.md`、`examples/plan_hooks_demo.py` 提供可信实验说明；真实服务和工具权限须由你判断。它们不属于74个正式增量任务，不把上游能力算个人新增。
