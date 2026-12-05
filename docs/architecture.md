# 架构与维护接口

MendTrace 保持同步 Agent Loop。普通 chat 与受控 task 共享推理内核，但配置、执行和验证边界不同。

```mermaid
flowchart TD
    CLI[cli.main / repair_cli] --> Chat[chat / Config]
    Chat --> Agent[Agent.chat]
    Agent --> Context[ContextManager]
    Agent --> Model[LLM / LiteLLM]
    Agent --> Host[宿主工具 / Hooks / MCP / AgentTool]
    Chat --> Session[Session / 文件 Checkpoint]
    CLI --> Run[tasks.run_cli / ControlledConfig]
    Run --> Controller[TaskController]
    Controller --> Agent
    Controller --> Budget[BudgetedModelClient]
    Budget --> Model
    Agent --> Dispatch[ToolDispatcher / Policy / Approval]
    Dispatch --> Backend[DockerBackend / worker]
    Controller --> Verify[Verifier / 冻结规则 / 新验证工作区]
    Verify --> Backend
    Controller --> Store[(TaskStore / SQLite)]
    Verify --> Evidence[ArtifactStore / ReportBuilder]
    Store --> Evidence
```

## 调用顺序与结果契约

普通 chat：CLI → Config → Agent.chat → ContextManager → LLM.chat → tool_calls → Pre Hook/Plan/Permission → Tool.execute → tool message → 下一轮。工具调用 ID 与 assistant/tool 消息配对；多调用可使用线程池。Session 存对话，文件 Checkpoint 存 Undo 字节。MCP/Hook/子 Agent 在宿主执行，不能当隔离层。

受控任务：TaskSpec 固定仓库/版本和范围 → inspect_repository → prepare_workspace → TaskStore → TaskController → 基线验证 → Agent 提议操作 → Dispatcher 校验/策略/审批 → Docker worker → 候选补丁 → 独立 Verifier → 判定及报告。先记录动作意图，再执行、记录结果。模型不能直接宣布 verified。

`Tool.execute(**kwargs) -> str` 兼容旧工具，`execute_result(context, **kwargs)` 提供结构化结果，统一渲染器生成模型可见文本。真实 status 决定结果，不能按 Error 前缀猜测。参数校验拒绝缺参、多参、错误类型和不可信 Schema 引用；无效输入不能触发工具副作用。接口见 [tools/base.py](../mendtrace/tools/base.py)、[runtime](../mendtrace/runtime/)。

## 固定输入、状态与恢复

TaskSpec 包含 task_id、source_type、issue_snapshot、repository_id、完整 base_commit、allowed_write_files/dirs、protected_paths、execution_profile_id、verification_profile_id、budget_limits、skill_refs 和 memory_refs。规范化 JSON 与 input_hash 绑定任务；不从任务文件接收任意宿主命令、挂载或镜像授权。

[repository](../mendtrace/repository/) 校验源 Git 身份、dirty 状态、路径和固定提交，创建带归属的独立工作区。清理须核对所有权，保留工件；Worktree 本身不是沙箱，也不自动提交或推送原仓库。

[storage](../mendtrace/storage/) 使用 SQLite 外键、版本迁移、短事务和有限锁等待。TaskStore 保存任务状态、版本化 lease/generation、动作、事件、审批、模型尝试和派生数据。大输出放在哈希工件中。网络/进程不放进长事务；数据库不能提供外部副作用 exactly-once。

```mermaid
stateDiagram-v2
    [*] --> created
    created --> preparing
    preparing --> ready
    ready --> running
    running --> verifying
    verifying --> running: 有限候选重试
    verifying --> verified
    running --> blocked
    blocked --> preparing: 经恢复检查
    running --> stopped
    running --> cancelled
    verifying --> failed
```

图展示主路径，完整合法边以 [lifecycle.py](../mendtrace/tasks/lifecycle.py) 的 TRANSITIONS 为准；终态 verified/failed/stopped/cancelled 不自动重开。unknown 是动作/证据不确定性，不是可直接跳转的任务终态。恢复核对输入、版本、候选哈希、lease 与实际容器资源；只允许可确认的原生只读动作，不重放未知 Shell/写入。CLI 的 resume --inspect 只观察。

## 执行与独立验证

[ExecutionProfile](../mendtrace/execution/profiles.py) 在可信控制面绑定不可变 image_id、固定命令 argv 和资源上限。默认 1 CPU、1 GiB 内存、128 pids、256 MiB tmpfs、120 秒命令超时；Profile 有额外有效范围校验。任务执行禁网、非 root、只读根、cap-drop、no-new-privileges，候选文件写范围与只读基线分开。

[freeze_profile](../mendtrace/verification/integrity.py) 冻结 node IDs、预期基线失败、测试/runner/config/保护资产哈希。Verifier 在新环境应用允许补丁，使用冻结测试判定。零收集、异常 skip/xfail、集合改变、越界补丁、保护资产篡改或关键证据缺失不得成功。参考 [verifier.py](../mendtrace/verification/verifier.py)；其结论仅覆盖冻结测试，并非绝对安全证明。

## 模型、上下文与扩展

[models](../mendtrace/models/) 的 BudgetedModelClient 与 BudgetManager 共享请求、Token、轮数和超时预算，受控 SingleAttemptModel 管理 SDK 重试边界。摘要、重试和 fallback 都需计入尝试；价格/usage 不明保持未知。ContextManager 三层压缩与 [contextual](../mendtrace/contextual/) 的事实重建配合，不能通过摘要扩大原授权。

| 模块 | 职责与不变量 |
|---|---|
| [policy](../mendtrace/policy/) / [runtime](../mendtrace/runtime/) | 参数及路径校验、精确审批作用域、统一分发；上下文材料不能批准操作 |
| [evidence](../mendtrace/evidence/) | 有关联 ID 的事件、限额捕获、脱敏、工件哈希与报告；导出不能凭模型文本改判定 |
| [evaluation](../mendtrace/evaluation/) | 冻结合成数据、标准补丁准入、固定分母、逐任务证据与对照；不外推真实模型成绩 |
| [skills](../mendtrace/skills/) | 显式 user/project 根、受限 YAML 头、限定名和 hash、按需正文/资源；不执行 Skill 脚本 |
| [indexing](../mendtrace/indexing/) | Python AST 符号、源哈希缓存、只读查询、预算内 RepoMap；不是精确动态调用图 |
| [memory](../mendtrace/memory/) | 提案/人工确认、revision/hash、仓库/版本/TTL 过滤、来源验证及治理；不自动永久确认 |

Skills 发现不会自动扫描目标仓库；最多受限条目、文件/头部大小及解析 token，拒绝标签、别名、重复/未知字段和链接。索引缓存是派生数据，源文件改变须失效。Memory 的人工确认不将正文升级为工具权限。[操作方式](usage.md) · [配置](configuration.md) · [安全](security.md)。
