# MendTrace 当前与目标系统架构

设计日期：2026-11-29；状态说明更新：2026-12-03。下文“已有/目标/未来”保留设计时点语义，不能用来判断当前实现状态。F001—F012的模块现已存在，实际验收状态见 [任务队列](development/task_index.md)，本轮独立复核见 [审计报告](audit/AUDIT_REPORT.md)。原基线 v0.23.0 / `8844c683af626ceef03ad31e6d34a9c234fc540b`。权威范围见 [总方案](../PLANS.md)。

## 1. 当前项目架构图（已有）

```mermaid
flowchart TD
    CLI["已有 CLI / REPL"] --> CFG["Config / dotenv"]
    CLI --> AG["已有 Agent.chat 同步循环"]
    AG --> CTX["ContextManager 三层压缩"]
    AG --> LLM["LLM / 可选 LiteLLM"]
    LLM --> API["模型 API"]
    AG --> HP["Pre Hook / Plan / Permission"]
    HP --> TOOLS["文件 / 搜索 / Bash / Todo / AgentTool"]
    TOOLS --> HOST["宿主文件与进程"]
    CLI --> SES["Session：消息持久化"]
    TOOLS --> CP["Checkpoint：文件字节 Undo"]
```

原源码根：`../mendtrace`。Agent.chat 调用 LLM.chat，解析 tool_calls，执行工具，将文本 tool message 放回历史。多调用有线程池。Agent 先 Pre Hook 再权限；Plan 已优先于普通批准。目录、Hook 和子进程不构成强隔离。

## 2. 目标系统架构图（计划）

```mermaid
flowchart TD
    U["用户 / 本地 Issue 快照"] --> CLI["新增 mendtrace 路由"]
    CLI --> CHAT["保留 chat：原通用交互能力"]
    CHAT --> CORE["复用 Agent / LLM / Context / Tools"]
    CLI --> TASK["新增 TaskController"]
    TASK --> GIT["新增 托管 Git 缓存 / Worktree"]
    TASK --> DB["新增 SQLite 事实存储"]
    TASK --> CORE
    CORE --> DIS["新增 ToolDispatcher"]
    DIS --> POL["新增 Schema / Plan / 路径 / 审批"]
    POL --> BACK["新增 DockerExecutionBackend"]
    subgraph EXEC["Linux 执行容器，无模型凭据"]
        BACK --> W["可信 Worker / 登记 argv"]
        W --> C["受限候选工作区"]
    end
    TASK --> VER["新增独立 Verifier"]
    VER --> FRESH["新环境：固定基线 + 允许 patch + 冻结测试"]
    TASK --> EVI["新增事件 / 工件 / 报告"]
    EVI --> DB
    TASK --> ADD["新增 Skills / RepoMap / 确认式 Memory"]
```

控制面为 Windows 宿主程序。模型 API 的网络访问仅在显式启用和预算允许时进行。执行容器无网络，不持有 API Key，不挂载应用状态。验证容器与候选容器分开。Docker 不可用返回 blocked，不把 FakeBackend/普通目录当安全替代。

## 3. 新旧模块关系图

```mermaid
flowchart LR
    A["原 agent.py"] --> A1["新增分发/停止/事实接入点，保留 Loop"]
    B["原 tools 和 Tool.execute"] --> B1["结构化结果 + 文本兼容渲染"]
    C["原 llm.py / context.py"] --> C1["统一预算 / 调用尝试 / 权威事实"]
    D["原 permissions / hooks / MCP"] --> D1["受控模式装配和策略"]
    E["原 Session / Checkpoint"] --> E1["关联任务，不取代事实库"]
    A1 --> N["新增 tasks / storage / execution / verification"]
    B1 --> N
    C1 --> N
    D1 --> N
    E1 --> N
    N --> O["新增 evidence / evaluation / skills / indexing / memory"]
```

不同时保留 corecoder 和 mendtrace 两份运行内核。未来包根 `../mendtrace`。原 CLI 可接受 argv，`repair_cli.main` 统一路由 `chat` 与 `task`；`__main__` 和 console script 指向同一路由。新模块随对应功能增加，不提前建立空框架。

## 4. 核心 Agent 执行流程图

```mermaid
flowchart TD
    IN["TaskSpec + 可信 Profile"] --> CHECK["Commit / 授权 / 预算 / 环境准入"]
    CHECK -->|失败| BLOCK["blocked + 原因"]
    CHECK --> BASE["托管 Worktree / 冻结验证资产"]
    BASE --> REP["独立基线测试"]
    REP -->|未复现或环境错误| BLOCK
    REP --> LOOP["原 Agent Loop"]
    LOOP --> MODEL["共享预算后调用 LLM"]
    MODEL -->|工具调用| DIS["Schema → 强制策略 → 审批 → 执行"]
    DIS --> SAVE["动作 / 事件 / 工件持久化"]
    SAVE --> LOOP
    MODEL -->|候选完成或检查点| PATCH["提取和检查允许补丁"]
    PATCH --> VER["新环境独立验证"]
    VER -->|通过| OK["verified + 证据包"]
    VER -->|失败且预算允许| LOOP
    VER -->|不可继续| END["failed / stopped / blocked"]
    LOOP -->|取消或崩溃| REC["关闭本任务资源 / unknown / 恢复检查"]
```

模型无工具调用只表示一次推理结束，不能写 verified。TaskController 执行验证/重试/停止。预算已耗尽时不为生成漂亮总结再调用 API。

## 5. 新增功能依赖图

下图含所有直接依赖，表及边集以 feature_dependencies.md 的 stage7-dependencies JSON 为准。

```mermaid
flowchart TD
    F001 --> F002
    F001 --> F003
    F002 --> F003
    F001 --> F004
    F002 --> F004
    F003 --> F004
    F001 --> F005
    F003 --> F005
    F004 --> F005
    F001 --> F006
    F003 --> F006
    F005 --> F006
    F001 --> F007
    F002 --> F007
    F003 --> F007
    F004 --> F007
    F005 --> F007
    F002 --> F008
    F003 --> F008
    F004 --> F008
    F005 --> F008
    F006 --> F008
    F007 --> F008
    F005 --> F009
    F006 --> F009
    F008 --> F009
    F004 --> F010
    F005 --> F010
    F006 --> F010
    F002 --> F011
    F004 --> F011
    F005 --> F011
    F006 --> F011
    F003 --> F012
    F004 --> F012
    F005 --> F012
    F006 --> F012
    F008 --> F012
```

## 6. 功能开发顺序图

```mermaid
flowchart LR
    G0["工程初始化 / 迁移 / 上游回归"] --> A["F001 → F002 → F003 → F004 → F005"]
    A --> B["F006 模型与上下文"]
    A --> C["F007 Docker 执行"]
    B --> D["F008 完整修复"]
    C --> D
    D --> E["F009 冻结评测"]
    E --> P["F010 → F011 → F012"]
    P --> V["增强对照 / 完整回归"]
```

箭头是技术前置，不是时间排期；不包含完成日期或开发周期。

## 7. 接口和主要数据结构

### 7.1 ToolResult 与分发

```text
ToolResult(
  schema_version=1, task_id, action_id, tool_call_id, tool_name,
  status: ok|error|denied|timeout|cancelled|unknown,
  error_code?, summary, exit_code?, stdout_preview, stderr_preview,
  artifact_refs[], truncated, captured_bytes, observed_bytes?, duration_ms
)
```

observed_bytes 无法确定时为 null；truncated 区分捕获不完整，不等同仅终端预览变短。未知 legacy 工具不得凭文本认定 ok。工具实现实际异常映射为稳定错误码，详细异常仅保存在脱敏工件。

`Tool.execute_result(context, **kwargs)->ToolResult`；`render_tool_result(result)->str` 供原 messages 使用。`ToolDispatcher.dispatch(tool_call, context)` 为受控统一入口，单调用/批量都走它，受控第一版串行。兼容 chat 路径保留原测试。

`ExecutionContext` 含 task/action ID、任务版本、策略版本、虚拟仓库根、审批服务、取消令牌、事件/工件接口；不含密钥。所有实际工具和上下文提供器受同一范围限制。

### 7.2 TaskSpec 与可信 Profile

```text
TaskSpec(schema_version=1, task_id, source_type, issue_snapshot,
 repository_id, base_commit, allowed_write_files[], allowed_write_dirs[],
 protected_paths[], execution_profile_id, verification_profile_id,
 budget_limits, skill_refs[], memory_refs[])
```

CLI 的本地 `--repo` 不写入公开夹具。任务变更保存不可变版本及哈希，不能原地放宽授权。路径是相对 POSIX 路径；拒绝绝对、盘符、UNC、穿越、链接及未处理的大小写冲突。源目录 dirty 默认阻止；明确忽略时只使用 Commit，不声称包含 dirty 输入。未提交快照导入暂不实现。

可信 ExecutionProfile 包含固定镜像摘要、资源限额、只读/可写挂载策略、固定命令表；VerificationProfile 包含冻结测试/runner/config 哈希、测试 ID、基线预期、回归项、超时。任务只能引用已登记 Profile；仓库不能自行提供可执行策略。命令用 `command_id` 映射固定 argv，不解析任意 shell 字符串。

### 7.3 策略和审批

`PolicyDecision(effect=allow|deny|ask, reason_code, normalized_operation, policy_version, required_scope)`。

顺序：Schema→能力/任务状态→Plan/保护路径/强制限制→审批→已信任扩展→执行。批准不能覆盖 deny；参数变化需新操作。审批绑定 task/version/tool/规范化参数 hash/路径/策略版本。只有已批准范围内的操作可任务预授权，不能沿用全局“工具名永远允许”。受控 Hook 不能在审批前执行任意代码；未登记 MCP 不装配，readOnlyHint 不是信任证明。

### 7.4 执行和验证接口

```text
ExecutionBackend.start(task_context)
ExecutionBackend.execute(operation, cancellation_token) -> ToolResult
ExecutionBackend.inspect(action_id) -> ExecutionInspection
ExecutionBackend.cancel(task_id)
ExecutionBackend.close()
Verifier.run_baseline(task) -> VerificationResult
Verifier.verify_patch(task, patch_artifact) -> VerificationResult
```

Docker CLI 只接参数列表。镜像内可信 Worker 用隔离 Python 启动，有限 stdin JSON 协议，模块安装目录只读且不受候选目录 shadow。输出包含版本、action ID和结构化结果；未知字段/协议错误不得当执行成功。Worker 家目录/Checkpoint 仅在独立临时区，不写控制面状态。

`VerificationResult`：baseline_commit、patch_sha256、verification_profile_hash、image_digest、test_ids、passed/failed/errors/skipped、integrity_checks、exit_code、artifact_refs、verdict/reason。保留每个测试结果，不能仅存计数。trusted runner 预先加载必要组件、控制插件/config来源；候选实现仍可影响进程，因而不承诺绝对防欺骗。

## 8. 数据表、事务与状态

| 迁移归属 | 表 / 关键字段 |
| --- | --- |
| F003 | repositories(id, source_identity, baseline_refs)；tasks(id, current_version, state, stop_reason, cancel_requested, created_at, updated_at)；task_versions(task_id, version, spec_json, spec_hash) |
| F003 | actions(id, task_id, tool_call_id, ordinal, state, args_hash, before_hash, after_hash, result_json, timestamps)；execution_leases(task_id, owner, heartbeat, expires_at)；session_links(task_id, session_id) |
| F003/F004 | approval_requests(id, task_id, operation_hash, policy_version, scope, state)；approval_decisions(request_id, decision, scope, confirmed_at) |
| F005 | events(task_id, sequence, action_id, type, payload_json, at)；artifacts(id, task_id, action_id, relative_path, sha256, bytes, media_type, complete) |
| F006 | llm_attempts(id, task_id, purpose, model, state, usage_json, usage_known, duration, error)；budget_usage(task_id, kind, reserved, consumed, unknown) |
| F011 | index_files(repository_id, revision, path, content_hash, parser_version, error)；symbols(file_id, kind, name, qualified_name, lineno, end_lineno, imports_json) |
| F012 | memory_entries(id, repository_id, scope, version_scope, status, expires_at, current_revision)；memory_revisions(entry_id, revision, content, content_hash, source_task, evidence_refs, confirmed_at) |

派生索引可重建；index_files的缓存唯一性包含repository/revision/path/content_hash/parser_version，查询用当前任务文件清单选择内容版本，避免同Commit不同候选Worktree串缓存。Memory 的正文以 SQLite 为准，文件只导出。数据库迁移有顺序号和校验，失败不继续写；先事务完成再触发外部动作。线程不共享默认 sqlite 连接；短事务/有限 busy timeout/串行写，禁止网络请求占锁。原 Session/Checkpoint 不搬成重复事实库。

任务：created→preparing→ready→running→verifying→verified；可转 blocked/failed/stopped/cancelled；验证失败且仍有预算可 verifying→running。终态不直接重开，恢复产生明确恢复记录/受控迁移，不覆盖历史。

动作：planned→running→succeeded/failed/denied/timed_out/cancelled/unknown。写意图后崩溃为 unknown，恢复 Inspector核对容器、文件哈希和工件。记录 before/after 哈希不是任意 Shell 回滚。取消先写请求，运行者有限周期检查，终态用事务 CAS 防止重复完成。只有 Verifier 能提交 verified。

## 9. 预算、上下文和证据流

`BudgetManager.reserve/record` 包围每个实际模型尝试，含摘要和 fallback；不能只包外层 Agent.chat。Token 输入估算包含 Schema/System和所有附件。未使用预留释放；失败请求 usage 未知单列，不填零。若用户要求金额约束而价格未知则拒绝付费；不承诺精确账单硬限。

`TaskFactsProvider.snapshot` 从权威状态重建 Commit、允许路径、当前动作、已验证事实和工件引用。`ContextAssembler.build` 先分配必需事实/输出预算，再容纳历史、Skills、Map、Memory。权威事实超预算时停止，不截掉授权后继续。原压缩仅管理会话内容，不改变事实。

事件关键字段脱敏，工件流式捕获有总量和单动作上限；必要证据缺失使验证无效。SQLite action/event 同事务；大文件先临时写完/hash/原子落位，再登记，故障产生可清理孤儿而非假工件。JSONL 是导出，不做第二真源。reasoning 全文默认不持久化，数据库和工件默认只在本地。

## 10. 运行与安全边界

执行环境默认无网络/模型凭据；控制面真实 API 需显式启用。目标仓库 .env 不被加载，敏感文件不进入快照。Docker 不是万能安全证明，测试也不是对任意恶意代码的数学保证。第一版只接可准入、可复现 Python 仓库任务，非法布局和不可复现返回 blocked。

所有将来的模块、表、CLI 和镜像在本阶段均未创建。当前验证只涉及设计文档完整性与原源码未改，不能声称以上结构已通过集成测试。
