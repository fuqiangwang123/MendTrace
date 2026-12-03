# 唯一正式开发任务队列

日期：2026-11-30。此文件中的queue JSON是开发任务状态唯一真源；PROGRESS是摘要，PLANS管范围，
feature_dependencies的stage7 JSON管38条功能依赖。不要再建平行任务清单或产品数据库来调度Codex。

G0准备已完成；用户已授权F001–F012按依赖自动开发。execution_authorized=true，常规人工门槛取消；未实现项仍PENDING，授权不等于已完成。
PACK-F01–F12仅为需求来源，完整映射见[需求映射](requirement_mapping.md)。

每次触发按workflow连续选择依赖就绪单元，跨单元共享同一个guard hold；仅遇真实停止条件才结束。队列结构、状态和既有完成证据不因本次规则同步改变。
Docker Desktop已安装且本轮引擎连接成功；原待验项仍待对应实际测试，不因安装自动转为完成。

## 顺序、后置联调与统一验收

推荐F001→F002→F003基础→F004→F005→F006→F007→F008→F003恢复联调→F009→F010→F011→F012。
F006/F007可技术独立，开发仍串行。F003.6是原规格约定的后置真实恢复门槛，不能阻塞F003基础消费者：
F004等只依赖F003.5基础验收；F003整体在.6前不得宣称真实恢复完成。
F009.1增加恢复集成门槛；这是原后置验收的子任务展开，不改变38条功能边。
无增强评测先验收，P1收益比较后做。各功能最后子任务同时承担学习、文档、审查和Git交付。

状态PENDING/IN_PROGRESS/BLOCKED/REVIEW_REQUIRED/LOCAL_COMPLETED/COMPLETED。
COMPLETED要求对应验收、真实测试、Codex代码与测试质量审查通过；不要求常规人工验收；
需等待push/CI的任务保持REVIEW_REQUIRED并记录相应状态，不放行下游。
commit_sha只记录已存在提交，不在同一提交中伪造自引用；后续独立记录或本地收尾记录保存。
真实隔离/Verifier/冻结分母等技术验收保持；由Codex执行，不逐项请求人工审核。Memory产品中的人工确认语义仍保留，开发流程不以人工代码审查为门槛。
没有授权或实际强度不满足时不选任务。工程准备不计入业务功能完成数。

下表“现有证据/缺口”保留需求导入时的源码基线分析，不表示当前完成状态；实时状态与验收证据仅以本文queue JSON及feature_acceptance为准。

| 功能 | 直接依赖 | 优先级 | 现有证据/缺口 | 核心验收 |
|---|---|---|---|---|
| F001 结构化工具结果与参数校验 | G0 | P0 | tools/base.py、agent.py、llm.py；test_core.py、test_tools.py、test_litellm.py；完整目标未实现 | 无效参数执行0次；状态由真实结果决定；JSON往返与旧文本接口通过 |
| F002 任务契约、Git基线与托管Worktree | F001 | P0 | cli.py、tools/edit.py、checkpoints.py；test_tools.py、test_checkpoints.py；完整目标未实现 | 固定完整SHA；源dirty字节不变；patch可应用；越界/非法布局拒绝 |
| F003 SQLite状态、取消与有限恢复 | F001、F002 | P0 | session.py、checkpoints.py、agent.py；test_session.py、test_session_catalog_cli.py、test_checkpoints.py；完整目标未实现 | 非法迁移不改状态；单owner；unknown不重放；DB失败阻止副作用；真实恢复后置 |
| F004 统一分发、路径策略与审批 | F001、F002、F003 | P0 | permissions.py、agent.py、hooks.py、mcp.py；test_permissions.py、test_plan_mode.py、test_safety_matrix.py、test_mcp.py；完整目标未实现 | deny/Plan不可被批准覆盖；旧审批不能跨任务；所有受控动作经统一入口 |
| F005 事件、审计、工件与报告 | F001、F003、F004 | P0 | cli.py、tools/bash.py、tools/edit.py；test_repl.py、test_tools.py、test_hooks.py；完整目标未实现 | 动作/事件关联；输出有界；hash和完整性可验证；跨分块秘密不泄露 |
| F006 上下文预算、任务事实与模型恢复 | F001、F003、F005 | P0 | llm.py、context.py、config.py、agent.py；test_core.py、test_context_rolling_summary.py、test_litellm.py；完整目标未实现 | 摘要/重试无旁路；事实不丢；unknown不补0；耗尽后不再调用 |
| F007 Docker执行后端与资源生命周期 | F001、F002、F003、F004、F005 | P0 | shell.py、tools/bash.py、tools/read.py、tools/write.py；test_shell.py、test_tools.py；完整目标未实现 | 真实无网络/凭据；保护路径不可写；任务资源回收；环境缺失blocked无宿主回退 |
| F008 修复编排与独立验证 | F002、F003、F004、F005、F006、F007 | P0 | agent.py、demo.py、tools/edit.py、tools/bash.py；test_core.py、test_demo.py、test_plan_mode.py；完整目标未实现 | 只有Verifier可verified；基线失败真实复现；新环境验证；篡改/零收集不通过 |
| F009 冻结任务集、评测与失败分析 | F005、F006、F008 | P0 | demo.py；evals/README.md为约定而非实现；test_demo.py；无领域评测runner测试；完整目标未实现 | 8题及独立故障集有hash；错patch失败；分母固定；脚本/真实分列；未知保持未知 |
| F010 精简原生Skills与渐进披露 | F004、F005、F006 | P1 | prompt.py、mcp.py；.agents是开发Skills，不是产品实现；test_mcp_prompts.py只验证MCP Prompt；完整目标未实现 | 未选正文不注入；来源/hash固定；不执行脚本或扩权；超限拒绝 |
| F011 Python AST、符号检索与RepoMap | F002、F004、F005、F006 | P1 | tools/grep.py、tools/glob_tool.py、tools/read.py；test_tools.py；完整目标未实现 | 真实行号/hash；新增/修改/删除失效；候选缓存不串；语法失败回退文本 |
| F012 人工确认的长期Memory | F003、F004、F005、F006、F008 | P1 | session.py、context.py仅会话历史/摘要；test_session.py、test_context_rolling_summary.py；完整目标未实现 | 未确认不召回；过滤生效；来源/revision可追溯；删除正文及索引；不扩权 |

## 三级验收状态（2026-12-01生效）

74子任务及其depends_on、阶段七38功能依赖原样保留，schema_version仍1；旧checkpoint和历史COMPLETED不改写。
新增LOCAL_COMPLETED须局部测试/必要集成、自审/安全、修复重测、真实本地Commit和实际SHA/evidence；默认无全量回归/Push。
同功能依赖可用LOCAL_COMPLETED，跨功能需feature_acceptance中的功能门禁COMPLETED（真实集中验收、Push及CI成功）。
feature_acceptance仅为原12功能的集中验收门禁，不是新增任务编号或第二队列。所有门禁初始PENDING，不能从已完成少量子任务推断功能已完成。
F003.foundation保存原F003.1–.5基础集中验收（含Push/CI），其消费者仍依赖F003.5；F003.6后置恢复及F003整体完成门槛不变。
子任务完成本地提交前可REVIEW_REQUIRED，提交后将实际SHA写queue/本地checkpoint再LOCAL_COMPLETED；不造自引用。
完整功能CI未通过不能COMPLETED；全部功能完成后执行workflow第三级最终验收，禁止自动合并main。
当前固定GPT-6.1 Sol/High；本轮规则同步不更改任何业务任务完成度或平台定时配置。

## 子任务状态（权威）

<!-- development-queue -->
```json
{
  "schema_version": 1,
  "tasks": [
    {
      "id": "F001.1",
      "feature": "F001",
      "scope": "结构化契约与JSON往返",
      "depends_on": [],
      "priority": "P0",
      "spec": "docs/specs/F001-structured-tool-results.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "六状态/错误码、版本及JSON往返；未知过程观测保留null；身份/工件引用保真；非法协议拒绝，既有文本工具行为不变",
      "verification": "tests/unit/test_tool_results.py；完整旧回归；专门代码/测试质量审查；不把本子任务当F001整体完成",
      "evidence": [
        "docs/development/F001.1-result-contract.md",
        "tests/unit/test_tool_results.py",
        "implementation: df60588c0cb6726d5b5d64b0f92fc0aff1e92f07",
        "fix: 7435c43c64eb7129b52c4b650b8f584baba67ecd",
        "https://github.com/fuqiangwang123/MendTrace/actions/runs/46577266846",
        "full CI: completed/success; 15/15 jobs succeeded",
        "local verification: .local/verification/run-tuozvlrn (568 passed, 1 skipped, 1 deselected)",
        "historical failed CI: https://github.com/fuqiangwang123/MendTrace/actions/runs/46576140054 (stale physical source-line inventory; retained)",
        "client UI: GPT-6.1 Sol 高; process model/effort introspection UNVERIFIED; interactive receipt recovery only",
        "receipt verification: .local/verification/run-vdsdu8sz (568 passed, 1 skipped, 1 deselected; Ruff/compileall/pip check/engineering gate passed)"
      ],
      "checkpoint": ".local/development/checkpoints/receipt-20261201-f0011-r1.json",
      "commit_sha": "7435c43c64eb7129b52c4b650b8f584baba67ecd",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS",
      "stop_reason": null
    },
    {
      "id": "F001.2",
      "feature": "F001",
      "scope": "Schema注册与参数验证",
      "depends_on": [
        "F001.1"
      ],
      "priority": "P0",
      "spec": "docs/specs/F001-structured-tool-results.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "无效参数执行0次；状态由真实结果决定；JSON往返与旧文本接口通过",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F001.2-validation.md",
        "tests/unit/test_tool_validation.py",
        "https://github.com/fuqiangwang123/MendTrace/actions/runs/46582389921",
        "17 validation tests; full local regression 585 passed, 1 skipped, 1 deselected"
      ],
      "checkpoint": ".local/development/checkpoints/f0012-20261201.json",
      "commit_sha": "cba899f9fcdf29b8ebaf5cff19ad5cbb8022d026",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F001.3",
      "feature": "F001",
      "scope": "内置操作复用与文本兼容",
      "depends_on": [
        "F001.2"
      ],
      "priority": "P0",
      "spec": "docs/specs/F001-structured-tool-results.md",
      "requested_effort": "Medium",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "无效参数执行0次；状态由真实结果决定；JSON往返与旧文本接口通过",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F001-F002-batch.md",
        "docs/development/F001-tool-results.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f001-f002-20261201.json",
      "commit_sha": "d30b7e3c6dcfd1b1098b12579a5a9fe37043fe74",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F001.4",
      "feature": "F001",
      "scope": "坏JSON保留解析错误",
      "depends_on": [
        "F001.3"
      ],
      "priority": "P0",
      "spec": "docs/specs/F001-structured-tool-results.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "无效参数执行0次；状态由真实结果决定；JSON往返与旧文本接口通过",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F001-F002-batch.md",
        "docs/development/F001-tool-results.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f001-f002-20261201.json",
      "commit_sha": "2a9222bb1b1778d7379fd749f7917fc30e797691",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F001.5",
      "feature": "F001",
      "scope": "Agent单/多调用关联接入",
      "depends_on": [
        "F001.4"
      ],
      "priority": "P0",
      "spec": "docs/specs/F001-structured-tool-results.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "无效参数执行0次；状态由真实结果决定；JSON往返与旧文本接口通过",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F001-tool-results.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f001-f002-20261201.json",
      "commit_sha": "f4430809c783b6d00fa734a843a180f08b819e4e",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F002.1",
      "feature": "F002",
      "scope": "TaskSpec契约",
      "depends_on": [
        "F001.5"
      ],
      "priority": "P0",
      "spec": "docs/specs/F002-task-git-workspace.md",
      "requested_effort": "Medium",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "固定完整SHA；源dirty字节不变；patch可应用；越界/非法布局拒绝",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F001-F002-batch.md",
        "docs/development/F002-task-workspace.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f001-f002-20261201.json",
      "commit_sha": "f4fdd5b6c4d51743831944685318b44e5ab552fc",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F002.2",
      "feature": "F002",
      "scope": "只读Git/dirty检查",
      "depends_on": [
        "F002.1"
      ],
      "priority": "P0",
      "spec": "docs/specs/F002-task-git-workspace.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "固定完整SHA；源dirty字节不变；patch可应用；越界/非法布局拒绝",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F001-F002-batch.md",
        "docs/development/F002-task-workspace.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f001-f002-20261201.json",
      "commit_sha": "c235e012c8a0b025165e57aaa2ab773120b62c80",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F002.3",
      "feature": "F002",
      "scope": "托管缓存与独立Worktree",
      "depends_on": [
        "F002.2"
      ],
      "priority": "P0",
      "spec": "docs/specs/F002-task-git-workspace.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "固定完整SHA；源dirty字节不变；patch可应用；越界/非法布局拒绝",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F001-F002-batch.md",
        "docs/development/F002-task-workspace.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f001-f002-20261201.json",
      "commit_sha": "65ac01e4f609a541cdaafd6ee86cc85529f7c0cc",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F002.4",
      "feature": "F002",
      "scope": "完整diff及允许新增文件导出",
      "depends_on": [
        "F002.3"
      ],
      "priority": "P0",
      "spec": "docs/specs/F002-task-git-workspace.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "固定完整SHA；源dirty字节不变；patch可应用；越界/非法布局拒绝",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F001-F002-batch.md",
        "docs/development/F002-task-workspace.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f001-f002-20261201.json",
      "commit_sha": "9d32d3fcc5de79568c9b0c2db4a191f64cd6450e",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F002.5",
      "feature": "F002",
      "scope": "归属、保全与安全清理",
      "depends_on": [
        "F002.4"
      ],
      "priority": "P0",
      "spec": "docs/specs/F002-task-git-workspace.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "固定完整SHA；源dirty字节不变；patch可应用；越界/非法布局拒绝",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F001-F002-batch.md",
        "docs/development/F002-task-workspace.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f001-f002-20261201.json",
      "commit_sha": "0d17d047c7c72dc7764e22ed9e17e388aeb8cf0a",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F003.1",
      "feature": "F003",
      "scope": "数据库迁移/外键",
      "depends_on": [
        "F001.5",
        "F002.5"
      ],
      "priority": "P0",
      "spec": "docs/specs/F003-task-state-recovery.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "非法迁移不改状态；单owner；unknown不重放；DB失败阻止副作用；真实恢复后置",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F003-state.md"
      ],
      "checkpoint": ".local/development/checkpoints/f003-f005-20261201.json",
      "commit_sha": "0e420b5e7419603d94dfdabb74ac76d5a9979212",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F003.2",
      "feature": "F003",
      "scope": "状态机与CAS",
      "depends_on": [
        "F003.1"
      ],
      "priority": "P0",
      "spec": "docs/specs/F003-task-state-recovery.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "非法迁移不改状态；单owner；unknown不重放；DB失败阻止副作用；真实恢复后置",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F003-state.md"
      ],
      "checkpoint": ".local/development/checkpoints/f003-f005-batch-20261201.json",
      "commit_sha": "59f33baf260ea4a710f8c78e8e5dcccc30fe0b33",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F003.3",
      "feature": "F003",
      "scope": "动作intent/result",
      "depends_on": [
        "F003.2"
      ],
      "priority": "P0",
      "spec": "docs/specs/F003-task-state-recovery.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "非法迁移不改状态；单owner；unknown不重放；DB失败阻止副作用；真实恢复后置",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F003-state.md"
      ],
      "checkpoint": ".local/development/checkpoints/f003-f005-batch-20261201.json",
      "commit_sha": "da4bf6f85cc472781846df55a61d40449fd11b69",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F003.4",
      "feature": "F003",
      "scope": "租约、心跳与持久取消",
      "depends_on": [
        "F003.3"
      ],
      "priority": "P0",
      "spec": "docs/specs/F003-task-state-recovery.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "非法迁移不改状态；单owner；unknown不重放；DB失败阻止副作用；真实恢复后置",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F003-state.md"
      ],
      "checkpoint": ".local/development/checkpoints/f003-f005-batch-20261201.json",
      "commit_sha": "59f33baf260ea4a710f8c78e8e5dcccc30fe0b33",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F003.5",
      "feature": "F003",
      "scope": "恢复Inspector协议",
      "depends_on": [
        "F003.4"
      ],
      "priority": "P0",
      "spec": "docs/specs/F003-task-state-recovery.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "非法迁移不改状态；单owner；unknown不重放；DB失败阻止副作用；真实恢复后置",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F003-state.md"
      ],
      "checkpoint": ".local/development/checkpoints/f003-f005-batch-20261201.json",
      "commit_sha": "59f33baf260ea4a710f8c78e8e5dcccc30fe0b33",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F003.6",
      "feature": "F003",
      "scope": "F007/F008真实执行恢复联调",
      "depends_on": [
        "F003.5",
        "F007.7",
        "F008.8"
      ],
      "priority": "P0",
      "spec": "docs/specs/F003-task-state-recovery.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "非法迁移不改状态；单owner；unknown不重放；DB失败阻止副作用；真实恢复后置",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F003-state.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "6381f3bf763d336936d030945519d055075d7943",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS",
      "docker_verification": "VERIFIED",
      "stop_reason": null
    },
    {
      "id": "F004.1",
      "feature": "F004",
      "scope": "路径与Operation规范化",
      "depends_on": [
        "F001.5",
        "F002.5",
        "F003.5"
      ],
      "priority": "P0",
      "spec": "docs/specs/F004-tool-policy-approval.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "deny/Plan不可被批准覆盖；旧审批不能跨任务；所有受控动作经统一入口",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "tests/unit/test_policy_paths.py",
        "tests/integration/test_policy_path_workspace.py",
        ".local/development/scheduled-20261201T163015Z/targeted-final.xml",
        "mendtrace/policy/operations.py",
        "tests/unit/test_policy_operations.py",
        ".local/development/scheduled-20261201T223319Z/targeted-final.xml",
        "operation implementation: fe48a56924789e5a93798f58181816f7fd7e4064",
        "path implementation: e2a5785787e80e62567f19b48e9755ff388b18a3",
        ".local/development/scheduled-20261201T223319Z/candidate-tests.xml (147 passed; full candidate Ruff/engineering passed)",
        "Dedicated code/test-quality self-review; no full F004 release"
      ],
      "checkpoint": ".local/development/checkpoints/scheduled-20261201T223319Z.json",
      "commit_sha": "fe48a56924789e5a93798f58181816f7fd7e4064",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS",
      "stop_reason": null
    },
    {
      "id": "F004.2",
      "feature": "F004",
      "scope": "强制决策优先级",
      "depends_on": [
        "F004.1"
      ],
      "priority": "P0",
      "spec": "docs/specs/F004-tool-policy-approval.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "deny/Plan不可被批准覆盖；旧审批不能跨任务；所有受控动作经统一入口",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F004-policy.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "3d19d8b08a2734f690ab8cd66658a00a296733ec",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F004.3",
      "feature": "F004",
      "scope": "审批范围/hash绑定与失效",
      "depends_on": [
        "F004.2"
      ],
      "priority": "P0",
      "spec": "docs/specs/F004-tool-policy-approval.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "deny/Plan不可被批准覆盖；旧审批不能跨任务；所有受控动作经统一入口",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F004-policy.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "ff8f0db8ec54aaff6011677884fb7cc4b000f569",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F004.4",
      "feature": "F004",
      "scope": "Agent统一分发入口",
      "depends_on": [
        "F004.3"
      ],
      "priority": "P0",
      "spec": "docs/specs/F004-tool-policy-approval.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "deny/Plan不可被批准覆盖；旧审批不能跨任务；所有受控动作经统一入口",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F004-policy.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "d16764ffae75aeac94b6eb0265f3ad7eb75abfc1",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F004.5",
      "feature": "F004",
      "scope": "受信任Hook/MCP装配",
      "depends_on": [
        "F004.4"
      ],
      "priority": "P0",
      "spec": "docs/specs/F004-tool-policy-approval.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "deny/Plan不可被批准覆盖；旧审批不能跨任务；所有受控动作经统一入口",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F004-policy.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "2d44aa6e3c7e0f395980c8559b9a985f7c124893",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F004.6",
      "feature": "F004",
      "scope": "拒绝无副作用负向集成",
      "depends_on": [
        "F004.5"
      ],
      "priority": "P0",
      "spec": "docs/specs/F004-tool-policy-approval.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "deny/Plan不可被批准覆盖；旧审批不能跨任务；所有受控动作经统一入口",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F004-policy.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "01fcc989d773ea409dc51b2a8a6774c4a0b37871",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F005.1",
      "feature": "F005",
      "scope": "版本化事件与序列",
      "depends_on": [
        "F001.5",
        "F003.5",
        "F004.6"
      ],
      "priority": "P0",
      "spec": "docs/specs/F005-events-artifacts-reports.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "动作/事件关联；输出有界；hash和完整性可验证；跨分块秘密不泄露",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F005-evidence.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "b21e159975f1b0440fd5c5a022ba733894308f66",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F005.2",
      "feature": "F005",
      "scope": "工件原子落位/hash",
      "depends_on": [
        "F005.1"
      ],
      "priority": "P0",
      "spec": "docs/specs/F005-events-artifacts-reports.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "动作/事件关联；输出有界；hash和完整性可验证；跨分块秘密不泄露",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F005-evidence.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "55d3cd5c033e4dad3c835bd61f863e986e8f5091",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F005.3",
      "feature": "F005",
      "scope": "有界流捕获与脱敏",
      "depends_on": [
        "F005.2"
      ],
      "priority": "P0",
      "spec": "docs/specs/F005-events-artifacts-reports.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "动作/事件关联；输出有界；hash和完整性可验证；跨分块秘密不泄露",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F005-evidence.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "e22a0d77eb9ead6e43784768354539cc96ca08da",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F005.4",
      "feature": "F005",
      "scope": "状态与事件事务一致性",
      "depends_on": [
        "F005.3"
      ],
      "priority": "P0",
      "spec": "docs/specs/F005-events-artifacts-reports.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "动作/事件关联；输出有界；hash和完整性可验证；跨分块秘密不泄露",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F005-evidence.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "b3bd259dd21ac64d289475c3f48169b67ad0ef02",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F005.5",
      "feature": "F005",
      "scope": "JSON/JSONL/Markdown报告导出",
      "depends_on": [
        "F005.4"
      ],
      "priority": "P0",
      "spec": "docs/specs/F005-events-artifacts-reports.md",
      "requested_effort": "Medium",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "动作/事件关联；输出有界；hash和完整性可验证；跨分块秘密不泄露",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F005-evidence.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "47f039265febd326500d0ab2534b56171b3640a8",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F005.6",
      "feature": "F005",
      "scope": "磁盘满、损坏与超量负向测试",
      "depends_on": [
        "F005.5"
      ],
      "priority": "P0",
      "spec": "docs/specs/F005-events-artifacts-reports.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "动作/事件关联；输出有界；hash和完整性可验证；跨分块秘密不泄露",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F005-evidence.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "818baa1178f9e0d87ace30cce646d8882a5c3930",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F006.1",
      "feature": "F006",
      "scope": "模型能力与预算limits",
      "depends_on": [
        "F001.5",
        "F003.5",
        "F005.6"
      ],
      "priority": "P0",
      "spec": "docs/specs/F006-context-budget-model.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "摘要/重试无旁路；事实不丢；unknown不补0；耗尽后不再调用",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F006-context-budget.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "6cee7b42ea9d66156c5499acc65878163acc2a66",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F006.2",
      "feature": "F006",
      "scope": "每次尝试reserve/record",
      "depends_on": [
        "F006.1"
      ],
      "priority": "P0",
      "spec": "docs/specs/F006-context-budget-model.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "摘要/重试无旁路；事实不丢；unknown不补0；耗尽后不再调用",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F006-context-budget.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "ff697630b45db1d17c3fde1dafa9976aa0efe81d",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F006.3",
      "feature": "F006",
      "scope": "摘要同预算入口",
      "depends_on": [
        "F006.2"
      ],
      "priority": "P0",
      "spec": "docs/specs/F006-context-budget-model.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "摘要/重试无旁路；事实不丢；unknown不补0；耗尽后不再调用",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F006-context-budget.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "062738a7ddd0910ae12acd91b1be0d0f98a78369",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F006.4",
      "feature": "F006",
      "scope": "权威事实重建与上下文裁剪",
      "depends_on": [
        "F006.3"
      ],
      "priority": "P0",
      "spec": "docs/specs/F006-context-budget-model.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "摘要/重试无旁路；事实不丢；unknown不补0；耗尽后不再调用",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F006-context-budget.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "bf46cf2b696637b66e1a2e684f6e951702a98d94",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F006.5",
      "feature": "F006",
      "scope": "有界重试/fallback/流式错误",
      "depends_on": [
        "F006.4"
      ],
      "priority": "P0",
      "spec": "docs/specs/F006-context-budget-model.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "摘要/重试无旁路；事实不丢；unknown不补0；耗尽后不再调用",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F006-context-budget.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "6afb863d2b7e61fe8bea66771c5473fd07efc1fd",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F006.6",
      "feature": "F006",
      "scope": "预算耗尽与故障评测",
      "depends_on": [
        "F006.5"
      ],
      "priority": "P0",
      "spec": "docs/specs/F006-context-budget-model.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "摘要/重试无旁路；事实不丢；unknown不补0；耗尽后不再调用",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F006-context-budget.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "8fb34ecae597e31958e315f94a52c678f497dfc1",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F007.1",
      "feature": "F007",
      "scope": "只读doctor与环境准入",
      "depends_on": [
        "F001.5",
        "F002.5",
        "F003.5",
        "F004.6",
        "F005.6"
      ],
      "priority": "P0",
      "spec": "docs/specs/F007-docker-execution.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "真实无网络/凭据；保护路径不可写；任务资源回收；环境缺失blocked无宿主回退",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/workflow.md",
        "docs/development/F007-docker.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "eb3559b37c3c1d679e91f284a5e4681b7a638680",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F007.2",
      "feature": "F007",
      "scope": "可信镜像及摘要",
      "depends_on": [
        "F007.1"
      ],
      "priority": "P0",
      "spec": "docs/specs/F007-docker-execution.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "真实无网络/凭据；保护路径不可写；任务资源回收；环境缺失blocked无宿主回退",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F007-docker.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "9fc08c38fcf4493361326b168065e8b8fce6d228",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F007.3",
      "feature": "F007",
      "scope": "挂载/PathMapper",
      "depends_on": [
        "F007.2"
      ],
      "priority": "P0",
      "spec": "docs/specs/F007-docker-execution.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "真实无网络/凭据；保护路径不可写；任务资源回收；环境缺失blocked无宿主回退",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F007-docker.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "bef595e0f7f020061651ceaf33460d78d38c111f",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F007.4",
      "feature": "F007",
      "scope": "可信Worker与登记argv",
      "depends_on": [
        "F007.3"
      ],
      "priority": "P0",
      "spec": "docs/specs/F007-docker-execution.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "真实无网络/凭据；保护路径不可写；任务资源回收；环境缺失blocked无宿主回退",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F007-docker.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "b853b224a0ab0b7003322953d68df2bb27fde238",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F007.5",
      "feature": "F007",
      "scope": "输出捕获、超时与取消",
      "depends_on": [
        "F007.4"
      ],
      "priority": "P0",
      "spec": "docs/specs/F007-docker-execution.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "真实无网络/凭据；保护路径不可写；任务资源回收；环境缺失blocked无宿主回退",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F007-docker.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "d1abd6ad87a3faf111707640fe7d36a250c72423",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F007.6",
      "feature": "F007",
      "scope": "资源inspect与恢复接入",
      "depends_on": [
        "F007.5"
      ],
      "priority": "P0",
      "spec": "docs/specs/F007-docker-execution.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "真实无网络/凭据；保护路径不可写；任务资源回收；环境缺失blocked无宿主回退",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F007-docker.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "2dbcc5936869402aab5c8a705dad2acec9cb5dd6",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F007.7",
      "feature": "F007",
      "scope": "真实隔离/资源限制负向验收",
      "depends_on": [
        "F007.6"
      ],
      "priority": "P0",
      "spec": "docs/specs/F007-docker-execution.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "真实无网络/凭据；保护路径不可写；任务资源回收；环境缺失blocked无宿主回退",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F007-docker.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "cd9907bf65c073bd1e6c0b3b3540b439c5f9d7b0",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F008.1",
      "feature": "F008",
      "scope": "Profile与verdict矩阵",
      "depends_on": [
        "F002.5",
        "F003.5",
        "F004.6",
        "F005.6",
        "F006.6",
        "F007.7"
      ],
      "priority": "P0",
      "spec": "docs/specs/F008-repair-independent-verification.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "只有Verifier可verified；基线失败真实复现；新环境验证；篡改/零收集不通过",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F008-verification.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "7dba2f77192dadbed4a38241d4941ef35d81cffb",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F008.2",
      "feature": "F008",
      "scope": "固定基线复现",
      "depends_on": [
        "F008.1"
      ],
      "priority": "P0",
      "spec": "docs/specs/F008-repair-independent-verification.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "只有Verifier可verified；基线失败真实复现；新环境验证；篡改/零收集不通过",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F008-verification.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "bd864b4e0efe2fe5b32f56df5ab935abdc4fe245",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F008.3",
      "feature": "F008",
      "scope": "验证资产冻结",
      "depends_on": [
        "F008.2"
      ],
      "priority": "P0",
      "spec": "docs/specs/F008-repair-independent-verification.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "只有Verifier可verified；基线失败真实复现；新环境验证；篡改/零收集不通过",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F008-verification.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "e562089dd51dc40bb294c305cf645b4f371b9ef6",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F008.4",
      "feature": "F008",
      "scope": "允许patch重建",
      "depends_on": [
        "F008.3"
      ],
      "priority": "P0",
      "spec": "docs/specs/F008-repair-independent-verification.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "只有Verifier可verified；基线失败真实复现；新环境验证；篡改/零收集不通过",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F008-verification.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "31a3d2d145e33fabf80fd7ea5f47525e22f69dd0",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F008.5",
      "feature": "F008",
      "scope": "可信runner/JUnit",
      "depends_on": [
        "F008.4"
      ],
      "priority": "P0",
      "spec": "docs/specs/F008-repair-independent-verification.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "只有Verifier可verified；基线失败真实复现；新环境验证；篡改/零收集不通过",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F008-verification.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "114281c0ea615082ed62e9328f7909f2ea4448ad",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F008.6",
      "feature": "F008",
      "scope": "Controller有界反馈",
      "depends_on": [
        "F008.5"
      ],
      "priority": "P0",
      "spec": "docs/specs/F008-repair-independent-verification.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "只有Verifier可verified；基线失败真实复现；新环境验证；篡改/零收集不通过",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F008-verification.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "b79599f3cf9aed5f6a51d3f18fc6ff31f33edf63",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F008.7",
      "feature": "F008",
      "scope": "取消/崩溃执行集成",
      "depends_on": [
        "F008.6"
      ],
      "priority": "P0",
      "spec": "docs/specs/F008-repair-independent-verification.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "只有Verifier可verified；基线失败真实复现；新环境验证；篡改/零收集不通过",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F008-verification.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "c2897c7d6f9b61f4cf0939d7c15840900cec8df7",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F008.8",
      "feature": "F008",
      "scope": "篡改、零收集及假成功负向验证",
      "depends_on": [
        "F008.7"
      ],
      "priority": "P0",
      "spec": "docs/specs/F008-repair-independent-verification.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "只有Verifier可verified；基线失败真实复现；新环境验证；篡改/零收集不通过",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F008-verification.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "d018d65c59e0ee0e73867c0c349d5b8fedc85dc0",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F009.1",
      "feature": "F009",
      "scope": "评测协议与指标",
      "depends_on": [
        "F005.6",
        "F006.6",
        "F008.8",
        "F003.6"
      ],
      "priority": "P0",
      "spec": "docs/specs/F009-evaluation-failure-analysis.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "8题及独立故障集有hash；错patch失败；分母固定；脚本/真实分列；未知保持未知",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F009-evaluation.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "4b07e9462ac40423153bae62d9e2ce8f55be9dc2",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F009.2",
      "feature": "F009",
      "scope": "4开发+4评估合成题及标准patch",
      "depends_on": [
        "F009.1"
      ],
      "priority": "P0",
      "spec": "docs/specs/F009-evaluation-failure-analysis.md",
      "requested_effort": "Medium",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "8题及独立故障集有hash；错patch失败；分母固定；脚本/真实分列；未知保持未知",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F009-evaluation.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "43dc35e2c71238b245b1b6bc15c06aae05874a70",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F009.3",
      "feature": "F009",
      "scope": "准入与分母冻结",
      "depends_on": [
        "F009.2"
      ],
      "priority": "P0",
      "spec": "docs/specs/F009-evaluation-failure-analysis.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "8题及独立故障集有hash；错patch失败；分母固定；脚本/真实分列；未知保持未知",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F009-evaluation.md"
      ],
      "checkpoint": ".local/development/checkpoints/finish-f003-f006-20261202.json",
      "commit_sha": "2228f40f5b5dcdaf8a3c76b787ee052b02a04683",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F009.4",
      "feature": "F009",
      "scope": "独立评测runner",
      "depends_on": [
        "F009.3"
      ],
      "priority": "P0",
      "spec": "docs/specs/F009-evaluation-failure-analysis.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "8题及独立故障集有hash；错patch失败；分母固定；脚本/真实分列；未知保持未知",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F009-evaluation.md",
        "tests/unit/test_eval_runner.py",
        ".local/development/scheduled-20261202T223611Z/actual-evaluation.json",
        "8/8 known-answer scripted Docker trials independently verified; not real-model repair rate"
      ],
      "checkpoint": ".local/development/checkpoints/scheduled-20261202T223611Z.json",
      "commit_sha": "0995c1ad3870f261920d8413a39fd638d9db23a9",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F009.5",
      "feature": "F009",
      "scope": "逐题重算/失败归因",
      "depends_on": [
        "F009.4"
      ],
      "priority": "P0",
      "spec": "docs/specs/F009-evaluation-failure-analysis.md",
      "requested_effort": "Medium",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "8题及独立故障集有hash；错patch失败；分母固定；脚本/真实分列；未知保持未知",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "tests/unit/test_eval_summary.py",
        "tests/unit/test_eval_cli.py",
        ".local/development/scheduled-20261202T223611Z/actual-summary-cli.json"
      ],
      "checkpoint": ".local/development/checkpoints/scheduled-20261202T223611Z.json",
      "commit_sha": "260899234d558b1469ab4dd790d70ec6a550341b",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F009.6",
      "feature": "F009",
      "scope": "P1单变量消融入口",
      "depends_on": [
        "F009.5"
      ],
      "priority": "P0",
      "spec": "docs/specs/F009-evaluation-failure-analysis.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "8题及独立故障集有hash；错patch失败；分母固定；脚本/真实分列；未知保持未知",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "tests/unit/test_eval_comparison.py",
        "tests/unit/test_eval_metrics.py",
        ".local/development/scheduled-20261202T223611Z/f0096.xml"
      ],
      "checkpoint": ".local/development/checkpoints/scheduled-20261202T223611Z.json",
      "commit_sha": "1fc608fe21a78bb75be9fa01d462960984c18f66",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F010.1",
      "feature": "F010",
      "scope": "元数据与安全YAML解析",
      "depends_on": [
        "F004.6",
        "F005.6",
        "F006.6"
      ],
      "priority": "P1",
      "spec": "docs/specs/F010-native-skills.md",
      "requested_effort": "Medium",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "未选正文不注入；来源/hash固定；不执行脚本或扩权；超限拒绝",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F010-skills.md",
        "tests/unit/test_skill_frontmatter.py"
      ],
      "checkpoint": ".local/development/checkpoints/scheduled-20261202T223611Z.json",
      "commit_sha": "d9541b0a39ce1b2980248dbce1fd967d7223f89a",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F010.2",
      "feature": "F010",
      "scope": "可信用户/项目来源",
      "depends_on": [
        "F010.1"
      ],
      "priority": "P1",
      "spec": "docs/specs/F010-native-skills.md",
      "requested_effort": "Medium",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "未选正文不注入；来源/hash固定；不执行脚本或扩权；超限拒绝",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F010-skills.md",
        "tests/unit/test_skill_discovery.py"
      ],
      "checkpoint": ".local/development/checkpoints/scheduled-20261202T223611Z.json",
      "commit_sha": "ce6fba5ec7ea41058803143d14021b676a9230dc",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F010.3",
      "feature": "F010",
      "scope": "名称冲突消歧",
      "depends_on": [
        "F010.2"
      ],
      "priority": "P1",
      "spec": "docs/specs/F010-native-skills.md",
      "requested_effort": "Medium",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "未选正文不注入；来源/hash固定；不执行脚本或扩权；超限拒绝",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F010-skills.md",
        "tests/unit/test_skill_registry.py"
      ],
      "checkpoint": ".local/development/checkpoints/scheduled-20261202T223611Z.json",
      "commit_sha": "76a3b0b46e610304dc456492d8b2d556f5f325e8",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F010.4",
      "feature": "F010",
      "scope": "显式CLI加载正文",
      "depends_on": [
        "F010.3"
      ],
      "priority": "P1",
      "spec": "docs/specs/F010-native-skills.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "未选正文不注入；来源/hash固定；不执行脚本或扩权；超限拒绝",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F010-skills.md",
        "tests/unit/test_skill_loader_cli.py"
      ],
      "checkpoint": ".local/development/checkpoints/scheduled-20261202T223611Z.json",
      "commit_sha": "02a8492de4a5a822b6a3f956e6381ab0e11a5e93",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F010.5",
      "feature": "F010",
      "scope": "共享预算与来源hash记录",
      "depends_on": [
        "F010.4"
      ],
      "priority": "P1",
      "spec": "docs/specs/F010-native-skills.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "未选正文不注入；来源/hash固定；不执行脚本或扩权；超限拒绝",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F010-skills.md",
        "tests/integration/test_skill_context.py"
      ],
      "checkpoint": ".local/development/checkpoints/scheduled-20261202T223611Z.json",
      "commit_sha": "a1017a78d991c31349156b5189ae01602977cdfc",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F010.6",
      "feature": "F010",
      "scope": "无/有Skill固定任务对照",
      "depends_on": [
        "F010.5"
      ],
      "priority": "P1",
      "spec": "docs/specs/F010-native-skills.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "未选正文不注入；来源/hash固定；不执行脚本或扩权；超限拒绝",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F010-skills.md",
        "tests/unit/test_eval_runner.py",
        "tests/integration/test_eval_docker_smoke.py"
      ],
      "checkpoint": ".local/development/checkpoints/scheduled-20261202T223611Z.json",
      "commit_sha": "6c7ab67b917cfa337d888d54b696c330d7cc9533",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F011.1",
      "feature": "F011",
      "scope": "Python解析夹具",
      "depends_on": [
        "F002.5",
        "F004.6",
        "F005.6",
        "F006.6"
      ],
      "priority": "P1",
      "spec": "docs/specs/F011-python-repomap.md",
      "requested_effort": "Medium",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "真实行号/hash；新增/修改/删除失效；候选缓存不串；语法失败回退文本",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F011-indexing.md",
        "tests/unit/test_python_syntax.py",
        "https://github.com/fuqiangwang123/MendTrace/actions/runs/47045446518"
      ],
      "checkpoint": ".local/development/checkpoints/scheduled-20261202T223611Z.json",
      "commit_sha": "832f46754727296cf61779cf78f18316bd83c85d",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F011.2",
      "feature": "F011",
      "scope": "定义/import符号模型",
      "depends_on": [
        "F011.1"
      ],
      "priority": "P1",
      "spec": "docs/specs/F011-python-repomap.md",
      "requested_effort": "Medium",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "真实行号/hash；新增/修改/删除失效；候选缓存不串；语法失败回退文本",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F011-indexing.md",
        "tests/unit/test_python_symbols.py",
        "https://github.com/fuqiangwang123/MendTrace/actions/runs/47045446518"
      ],
      "checkpoint": ".local/development/checkpoints/scheduled-20261202T223611Z.json",
      "commit_sha": "8cac5faa858d328d46997edf7d0dddd2d9664e18",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F011.3",
      "feature": "F011",
      "scope": "内容hash缓存与删除",
      "depends_on": [
        "F011.2"
      ],
      "priority": "P1",
      "spec": "docs/specs/F011-python-repomap.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "真实行号/hash；新增/修改/删除失效；候选缓存不串；语法失败回退文本",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F011-indexing.md",
        "tests/integration/test_index_invalidation.py",
        "https://github.com/fuqiangwang123/MendTrace/actions/runs/47045446518"
      ],
      "checkpoint": ".local/development/checkpoints/scheduled-20261202T223611Z.json",
      "commit_sha": "e7c7c63e027422be1cb70849f3d0d1c7b9256ea6",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F011.4",
      "feature": "F011",
      "scope": "符号查询与确定性排序",
      "depends_on": [
        "F011.3"
      ],
      "priority": "P1",
      "spec": "docs/specs/F011-python-repomap.md",
      "requested_effort": "Medium",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "真实行号/hash；新增/修改/删除失效；候选缓存不串；语法失败回退文本",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F011-indexing.md",
        ".local/development/interactive-20261203-resume/F011.4-candidate.xml",
        "42 passed101.24s; candidate engineering/Ruff/Gitleaks passed; inherited actual Docker2 passed58.57s",
        "https://github.com/fuqiangwang123/MendTrace/actions/runs/47045446518"
      ],
      "checkpoint": ".local/development/checkpoints/interactive-20261203-resume.json",
      "commit_sha": "17600a0473ba58cca8c8ce0eb344de460c933b0b",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F011.5",
      "feature": "F011",
      "scope": "预算内RepoMap",
      "depends_on": [
        "F011.4"
      ],
      "priority": "P1",
      "spec": "docs/specs/F011-python-repomap.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "真实行号/hash；新增/修改/删除失效；候选缓存不串；语法失败回退文本",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F011-indexing.md",
        ".local/development/interactive-20261203-resume/F011.5-candidate.xml",
        "44 passed109.49s; engineering/Ruff/Gitleaks passed",
        "https://github.com/fuqiangwang123/MendTrace/actions/runs/47045446518"
      ],
      "checkpoint": ".local/development/checkpoints/interactive-20261203-resume.json",
      "commit_sha": "fcc7aeebe4c6131914b734b3e85a22274f496515",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F011.6",
      "feature": "F011",
      "scope": "grep基线对照",
      "depends_on": [
        "F011.5"
      ],
      "priority": "P1",
      "spec": "docs/specs/F011-python-repomap.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "真实行号/hash；新增/修改/删除失效；候选缓存不串；语法失败回退文本",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F011-indexing.md",
        ".local/development/interactive-20261203-resume/F011.6-candidate.xml",
        "33 passed65.03s; engineering/Ruff/Gitleaks passed",
        "https://github.com/fuqiangwang123/MendTrace/actions/runs/47045446518"
      ],
      "checkpoint": ".local/development/checkpoints/interactive-20261203-resume.json",
      "commit_sha": "f900ec59b6e1f77ba10608bf2b95dfe3325a76e8",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F012.1",
      "feature": "F012",
      "scope": "Memory表与修订",
      "depends_on": [
        "F003.5",
        "F004.6",
        "F005.6",
        "F006.6",
        "F008.8"
      ],
      "priority": "P1",
      "spec": "docs/specs/F012-confirmed-memory.md",
      "requested_effort": "Medium",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "未确认不召回；过滤生效；来源/revision可追溯；删除正文及索引；不扩权",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F012-memory.md",
        ".local/development/f012/public-full-final.log",
        ".local/development/f012/migration-final.xml:60 passed",
        ".local/development/f012/public-memory-final.xml:1 passed48.03s; fixed no/with Memory both verified,2 scripted calls each; verified source/restart/other Worktree and damaged evidence tested",
        ".local/development/f012/short-public-eval.xml:3 passed138.65s",
        ".local/development/f012/wheel-tests.xml:57 passed1 warning; public wheel124 exact source files; Build/Twine/secrets passed; no real model effect measured",
        "https://github.com/fuqiangwang123/MendTrace/actions/runs/47051975006",
        "docs/development/system-acceptance.md",
        "Final clean public source:1438 passed67 skipped1 deselected762.24s; engineering/Ruff/compile/dependency/demo all0",
        ".local/development/f012/final-system-evaluation.json:8/8 admitted and verified;16 scripted requests24 actions0 tool failures; all reports recomputed without evidence issues"
      ],
      "checkpoint": ".local/development/checkpoints/interactive-20261203-f012.json",
      "commit_sha": "9d0e05477829f79b3120d03a0ac6cc02a21c1c88",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F012.2",
      "feature": "F012",
      "scope": "提案/人工确认",
      "depends_on": [
        "F012.1"
      ],
      "priority": "P1",
      "spec": "docs/specs/F012-confirmed-memory.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "未确认不召回；过滤生效；来源/revision可追溯；删除正文及索引；不扩权",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F012-memory.md",
        ".local/development/f012/public-full-final.log",
        ".local/development/f012/migration-final.xml:60 passed",
        ".local/development/f012/public-memory-final.xml:1 passed48.03s; fixed no/with Memory both verified,2 scripted calls each; verified source/restart/other Worktree and damaged evidence tested",
        ".local/development/f012/short-public-eval.xml:3 passed138.65s",
        ".local/development/f012/wheel-tests.xml:57 passed1 warning; public wheel124 exact source files; Build/Twine/secrets passed; no real model effect measured",
        "https://github.com/fuqiangwang123/MendTrace/actions/runs/47051975006",
        "docs/development/system-acceptance.md",
        "Final clean public source:1438 passed67 skipped1 deselected762.24s; engineering/Ruff/compile/dependency/demo all0",
        ".local/development/f012/final-system-evaluation.json:8/8 admitted and verified;16 scripted requests24 actions0 tool failures; all reports recomputed without evidence issues"
      ],
      "checkpoint": ".local/development/checkpoints/interactive-20261203-f012.json",
      "commit_sha": "df899ce63cedb7ee2bd5119b6b0f3a02db2bfc5a",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F012.3",
      "feature": "F012",
      "scope": "仓库/版本/TTL过滤",
      "depends_on": [
        "F012.2"
      ],
      "priority": "P1",
      "spec": "docs/specs/F012-confirmed-memory.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "未确认不召回；过滤生效；来源/revision可追溯；删除正文及索引；不扩权",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F012-memory.md",
        ".local/development/f012/public-full-final.log",
        ".local/development/f012/migration-final.xml:60 passed",
        ".local/development/f012/public-memory-final.xml:1 passed48.03s; fixed no/with Memory both verified,2 scripted calls each; verified source/restart/other Worktree and damaged evidence tested",
        ".local/development/f012/short-public-eval.xml:3 passed138.65s",
        ".local/development/f012/wheel-tests.xml:57 passed1 warning; public wheel124 exact source files; Build/Twine/secrets passed; no real model effect measured",
        "https://github.com/fuqiangwang123/MendTrace/actions/runs/47051975006",
        "docs/development/system-acceptance.md",
        "Final clean public source:1438 passed67 skipped1 deselected762.24s; engineering/Ruff/compile/dependency/demo all0",
        ".local/development/f012/final-system-evaluation.json:8/8 admitted and verified;16 scripted requests24 actions0 tool failures; all reports recomputed without evidence issues"
      ],
      "checkpoint": ".local/development/checkpoints/interactive-20261203-f012.json",
      "commit_sha": "16c6855aa25b8b8e87711d700aa909a412f94d5b",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F012.4",
      "feature": "F012",
      "scope": "显式关键词检索",
      "depends_on": [
        "F012.3"
      ],
      "priority": "P1",
      "spec": "docs/specs/F012-confirmed-memory.md",
      "requested_effort": "Medium",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "未确认不召回；过滤生效；来源/revision可追溯；删除正文及索引；不扩权",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F012-memory.md",
        ".local/development/f012/public-full-final.log",
        ".local/development/f012/migration-final.xml:60 passed",
        ".local/development/f012/public-memory-final.xml:1 passed48.03s; fixed no/with Memory both verified,2 scripted calls each; verified source/restart/other Worktree and damaged evidence tested",
        ".local/development/f012/short-public-eval.xml:3 passed138.65s",
        ".local/development/f012/wheel-tests.xml:57 passed1 warning; public wheel124 exact source files; Build/Twine/secrets passed; no real model effect measured",
        "https://github.com/fuqiangwang123/MendTrace/actions/runs/47051975006",
        "docs/development/system-acceptance.md",
        "Final clean public source:1438 passed67 skipped1 deselected762.24s; engineering/Ruff/compile/dependency/demo all0",
        ".local/development/f012/final-system-evaluation.json:8/8 admitted and verified;16 scripted requests24 actions0 tool failures; all reports recomputed without evidence issues"
      ],
      "checkpoint": ".local/development/checkpoints/interactive-20261203-f012.json",
      "commit_sha": "92a7dda0c86ab819f581df111293d843d24a9b15",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F012.5",
      "feature": "F012",
      "scope": "更新/禁用/删除正文及索引",
      "depends_on": [
        "F012.4"
      ],
      "priority": "P1",
      "spec": "docs/specs/F012-confirmed-memory.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "未确认不召回；过滤生效；来源/revision可追溯；删除正文及索引；不扩权",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F012-memory.md",
        ".local/development/f012/public-full-final.log",
        ".local/development/f012/migration-final.xml:60 passed",
        ".local/development/f012/public-memory-final.xml:1 passed48.03s; fixed no/with Memory both verified,2 scripted calls each; verified source/restart/other Worktree and damaged evidence tested",
        ".local/development/f012/short-public-eval.xml:3 passed138.65s",
        ".local/development/f012/wheel-tests.xml:57 passed1 warning; public wheel124 exact source files; Build/Twine/secrets passed; no real model effect measured",
        "https://github.com/fuqiangwang123/MendTrace/actions/runs/47051975006",
        "docs/development/system-acceptance.md",
        "Final clean public source:1438 passed67 skipped1 deselected762.24s; engineering/Ruff/compile/dependency/demo all0",
        ".local/development/f012/final-system-evaluation.json:8/8 admitted and verified;16 scripted requests24 actions0 tool failures; all reports recomputed without evidence issues"
      ],
      "checkpoint": ".local/development/checkpoints/interactive-20261203-f012.json",
      "commit_sha": "81286736e091823b97584478ac97f4d3a8a1ddb8",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F012.6",
      "feature": "F012",
      "scope": "来源与上下文集成",
      "depends_on": [
        "F012.5"
      ],
      "priority": "P1",
      "spec": "docs/specs/F012-confirmed-memory.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "未确认不召回；过滤生效；来源/revision可追溯；删除正文及索引；不扩权",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F012-memory.md",
        ".local/development/f012/public-full-final.log",
        ".local/development/f012/migration-final.xml:60 passed",
        ".local/development/f012/public-memory-final.xml:1 passed48.03s; fixed no/with Memory both verified,2 scripted calls each; verified source/restart/other Worktree and damaged evidence tested",
        ".local/development/f012/short-public-eval.xml:3 passed138.65s",
        ".local/development/f012/wheel-tests.xml:57 passed1 warning; public wheel124 exact source files; Build/Twine/secrets passed; no real model effect measured",
        "https://github.com/fuqiangwang123/MendTrace/actions/runs/47051975006",
        "docs/development/system-acceptance.md",
        "Final clean public source:1438 passed67 skipped1 deselected762.24s; engineering/Ruff/compile/dependency/demo all0",
        ".local/development/f012/final-system-evaluation.json:8/8 admitted and verified;16 scripted requests24 actions0 tool failures; all reports recomputed without evidence issues"
      ],
      "checkpoint": ".local/development/checkpoints/interactive-20261203-f012.json",
      "commit_sha": "159d4617b38549314a9a9b63fd48dc59ef273610",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    {
      "id": "F012.7",
      "feature": "F012",
      "scope": "无Memory固定任务对照",
      "depends_on": [
        "F012.6"
      ],
      "priority": "P1",
      "spec": "docs/specs/F012-confirmed-memory.md",
      "requested_effort": "High",
      "actual_effort": "UNVERIFIED",
      "design_approved": true,
      "execution_authorized": true,
      "human_review_required": false,
      "status": "COMPLETED",
      "acceptance": "未确认不召回；过滤生效；来源/revision可追溯；删除正文及索引；不扩权",
      "verification": "对应规格第20–24节；先验证原实现，再按真实缺口增量；默认离线",
      "evidence": [
        "docs/development/F012-memory.md",
        ".local/development/f012/public-full-final.log",
        ".local/development/f012/migration-final.xml:60 passed",
        ".local/development/f012/public-memory-final.xml:1 passed48.03s; fixed no/with Memory both verified,2 scripted calls each; verified source/restart/other Worktree and damaged evidence tested",
        ".local/development/f012/short-public-eval.xml:3 passed138.65s",
        ".local/development/f012/wheel-tests.xml:57 passed1 warning; public wheel124 exact source files; Build/Twine/secrets passed; no real model effect measured",
        "https://github.com/fuqiangwang123/MendTrace/actions/runs/47051975006",
        "docs/development/system-acceptance.md",
        "Final clean public source:1438 passed67 skipped1 deselected762.24s; engineering/Ruff/compile/dependency/demo all0",
        ".local/development/f012/final-system-evaluation.json:8/8 admitted and verified;16 scripted requests24 actions0 tool failures; all reports recomputed without evidence issues"
      ],
      "checkpoint": ".local/development/checkpoints/interactive-20261203-f012.json",
      "commit_sha": "e78cbb0827ca0be484969f373c894af620fe0041",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    }
  ],
  "execution_policy": {
    "authorization_date": "2026-12-01",
    "model": "gpt-6.1-sol",
    "fixed_effort_fallback": "high",
    "billing": "ChatGPT Plus included Codex usage only",
    "frequency_hours": 6,
    "parallel_writers": 1,
    "manual_pilot_required": false,
    "schedule_configured": true
  },
  "feature_acceptance": {
    "F001": {
      "status": "COMPLETED",
      "evidence": [
        "docs/development/F001-tool-results.md",
        "https://github.com/fuqiangwang123/MendTrace/actions/runs/46632142473"
      ],
      "commit_sha": "67caeca3fa8196b2a97664bd42d4510766eea16b",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    "F002": {
      "status": "COMPLETED",
      "evidence": [
        "docs/development/F002-task-workspace.md",
        "https://github.com/fuqiangwang123/MendTrace/actions/runs/46637153766"
      ],
      "commit_sha": "eb11459e124a807d7679d7390438184cb91dd895",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    "F003": {
      "status": "COMPLETED",
      "evidence": [
        "docs/development/F003-state.md",
        "https://github.com/fuqiangwang123/MendTrace/actions/runs/46875569556"
      ],
      "commit_sha": "80ae5446837a20e11233b5c145aa24fa30b7cc5c",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS",
      "foundation": {
        "status": "COMPLETED",
        "evidence": [
          "docs/development/F003-state.md",
          "https://github.com/fuqiangwang123/MendTrace/actions/runs/46643143559"
        ],
        "commit_sha": "41f23fe9a6606340e8870f17b17b9d94033d0d75",
        "backup_status": "PUSH_VERIFIED",
        "ci_status": "SUCCESS"
      }
    },
    "F004": {
      "status": "COMPLETED",
      "evidence": [
        "docs/development/F004-policy.md",
        "https://github.com/fuqiangwang123/MendTrace/actions/runs/46797168022"
      ],
      "commit_sha": "b5351715dc749f03f19c257db5de07fa62a87320",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    "F005": {
      "status": "COMPLETED",
      "evidence": [
        "docs/development/F005-evidence.md",
        "https://github.com/fuqiangwang123/MendTrace/actions/runs/46802942755"
      ],
      "commit_sha": "a84d818ad41742b629c745079030edf46828d5ed",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    "F006": {
      "status": "COMPLETED",
      "evidence": [
        "docs/development/F006-context-budget.md",
        "https://github.com/fuqiangwang123/MendTrace/actions/runs/46808278597"
      ],
      "commit_sha": "cc397f2953f830860261a8a3525697f2924c2ad8",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    "F007": {
      "status": "COMPLETED",
      "evidence": [
        "docs/development/F007-docker.md",
        "https://github.com/fuqiangwang123/MendTrace/actions/runs/46819431712"
      ],
      "commit_sha": "4730ad7bbc09d97e14c63ef97dd1022093743bba",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    "F008": {
      "status": "COMPLETED",
      "evidence": [
        "docs/development/F008-verification.md",
        "https://github.com/fuqiangwang123/MendTrace/actions/runs/46867842120"
      ],
      "commit_sha": "d018d65c59e0ee0e73867c0c349d5b8fedc85dc0",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    "F009": {
      "status": "COMPLETED",
      "evidence": [
        "docs/development/F009-evaluation.md",
        ".local/development/scheduled-20261202T223611Z/full-short-path.xml",
        ".local/development/scheduled-20261202T223611Z/faults-and-admission.xml",
        ".local/development/scheduled-20261202T223611Z/docker-smoke.xml",
        ".local/development/scheduled-20261202T223611Z/actual-evaluation.json",
        "https://github.com/fuqiangwang123/MendTrace/actions/runs/46993726923"
      ],
      "commit_sha": "c4c4bff774d8e89239cbae82b2c7673bf99407f1",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS"
    },
    "F010": {
      "status": "COMPLETED",
      "evidence": [
        "docs/development/F010-skills.md",
        "official scripts/verify.py --short-temp --demo:1337 passed,63 skipped,1 deselected; Ruff/compileall/pip check/engineering/demo passed",
        "same-source scripted Docker comparison:8/8 baseline and8/8 skills,delta0; all16 reports revalidated; no real model effect",
        "Docker selected-skill CI smoke:1 passed41.70s",
        "build/Twine/distribution passed; installed wheel109 exact source files; resources43 passed1 skipped; explicit skills CLI verified",
        "dedicated code/test quality/security review passed; awaiting source push and exact-SHA CI",
        "https://github.com/fuqiangwang123/MendTrace/actions/runs/47001137686 completed/success16/16; exact remote source verified"
      ],
      "commit_sha": "e34e8182a36710478e66aa5512c8a21f89345642",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS",
      "checkpoint": ".local/development/checkpoints/scheduled-20261202T223611Z.json"
    },
    "F011": {
      "status": "COMPLETED",
      "evidence": [
        "docs/development/F011-indexing.md",
        "Final source scripts/verify.py --short-temp --demo:1422 passed66 skipped1 deselected837.34s; engineering/Ruff/compile/dependency/demo all0",
        "Final source Docker:8 new admissions;8/8 baseline and8/8 live RepoMap;16 reports revalidated; no real-model effect measured",
        "Final immutable-image controlled CLI3 passed; deep candidate smoke blocked on src.app import, same-source/same-assertion short-root retry1 passed58.54s; failure preserved",
        "Build/Twine/distribution passed; installed wheel118 source files match; resources43 passed1 skipped14.96s",
        "Dedicated code/test/security review and fixed8 native grep/index comparison; source pushed; exact CI success16/16",
        "https://github.com/fuqiangwang123/MendTrace/actions/runs/47045446518 completed/success16/16; exact source and develop backup verified"
      ],
      "commit_sha": "aa300dbeb1d454099faa783d3d5b04c34d829580",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS",
      "checkpoint": ".local/development/checkpoints/interactive-20261203-resume.json"
    },
    "F012": {
      "status": "COMPLETED",
      "evidence": [
        "docs/development/F012-memory.md",
        "docs/development/system-acceptance.md",
        "Final clean public source:1438 passed67 skipped1 deselected762.24s; engineering/Ruff/compile/dependency/demo all0",
        ".local/development/f012/final-system-evaluation.json:8/8 admitted and verified;16 scripted requests24 actions0 tool failures; all reports recomputed without evidence issues",
        ".local/development/f012/public-full-final.log",
        ".local/development/f012/migration-final.xml:60 passed",
        ".local/development/f012/public-memory-final.xml:1 passed48.03s; fixed no/with Memory both verified,2 scripted calls each; verified source/restart/other Worktree and damaged evidence tested",
        ".local/development/f012/short-public-eval.xml:3 passed138.65s",
        ".local/development/f012/wheel-tests.xml:57 passed1 warning; public wheel124 exact source files; Build/Twine/secrets passed; no real model effect measured",
        "https://github.com/fuqiangwang123/MendTrace/actions/runs/47051975006"
      ],
      "commit_sha": "ae5db00e5ef378a4c92d18f206ded1d10b0a3e06",
      "backup_status": "PUSH_VERIFIED",
      "ci_status": "SUCCESS",
      "checkpoint": ".local/development/checkpoints/interactive-20261203-f012.json"
    }
  },
  "acceptance_policy_version": 2,
  "environment_constraints": {
    "docker": "AVAILABLE_VERIFIED",
    "reason": "2026-12-03 actual desktop-linux engine verified; final F011 image built,8 frozen cases admitted and both8-case Docker/independent-Verifier runs passed. Per-feature full acceptance/CI remains authoritative.",
    "resume_when": "Verify engine on each real run; missing/failing feature-specific Docker evidence stays pending until actual tests pass; never install Docker/WSL automatically.",
    "automatic_install": false
  }
}
```

## 后续试运行

用户已授权开始F001.1，按依赖逐个执行，不执行PACK平行队列。自动验证互斥/崩溃恢复，不需额外人工监督试运行。
只有一个写入型定时任务；平台入口、权限与运行结果不可验证时明确记录，不冒充已启动。


## 2026-12-03：最终操作手册与人工验收准备

已新增[中文用户指南](../user-guide/00-START-HERE.md)、12例体验（10基础/2综合）与74子任务映射，独立夹具支持新目录恢复。未改正式74项/38依赖/业务完成状态。无真实模型请求；人工验收全部待本人。类型诊断139条未通过及审阅覆盖限制见docs/audit；工程测试、Git及精确CI以本轮TEST_VERIFICATION后续回执为准。main/Release未操作，专项压力不纳入当前个人原型验收。
