# 功能开发索引

G0 为工程初始化，不是业务功能。G0 验收后仅 F001 满足前置条件；其余必须等待相关依赖验收。每份规格第20—24节给出单元、集成、回归、手动与验收要求。

| 功能 | 状态 | 规格 | 优先级及前置 |
|---|---|---|---|
| F001 结构化工具结果与参数校验 | 未开始 | [F001-structured-tool-results.md](../specs/F001-structured-tool-results.md) | 状态：阶段七已确认设计，未实现。优先级：P0。旧编号：F02。前置依赖：工程初始化 G0。 |
| F002 任务契约、Git基线与独立Worktree | 未开始 | [F002-task-git-workspace.md](../specs/F002-task-git-workspace.md) | 状态：阶段七已确认设计，未实现。优先级：P0。旧编号：F01。前置依赖：F001。 |
| F003 SQLite任务状态、取消与有限恢复 | 未开始 | [F003-task-state-recovery.md](../specs/F003-task-state-recovery.md) | 状态：阶段七已确认设计，未实现。优先级：P0。旧编号：F05。前置依赖：F001、F002。 |
| F004 统一工具分发、路径策略与审批 | 未开始 | [F004-tool-policy-approval.md](../specs/F004-tool-policy-approval.md) | 状态：阶段七已确认设计，未实现。优先级：P0。旧编号：F03。前置依赖：F001、F002、F003。 |
| F005 持久事件、审计、工件与报告 | 未开始 | [F005-events-artifacts-reports.md](../specs/F005-events-artifacts-reports.md) | 状态：阶段七已确认设计，未实现。优先级：P0。旧编号：F06。前置依赖：F001、F003、F004。 |
| F006 上下文预算、任务事实与模型恢复 | 未开始 | [F006-context-budget-model.md](../specs/F006-context-budget-model.md) | 状态：阶段七已确认设计，未实现。优先级：P0。旧编号：F07。前置依赖：F001、F003、F005。 |
| F007 Docker执行后端与资源生命周期 | 未开始 | [F007-docker-execution.md](../specs/F007-docker-execution.md) | 状态：阶段七已确认设计，未实现。优先级：P0。旧编号：F04。前置依赖：F001、F002、F003、F004、F005。 |
| F008 受控修复编排与独立验证 | 未开始 | [F008-repair-independent-verification.md](../specs/F008-repair-independent-verification.md) | 状态：阶段七已确认设计，未实现。优先级：P0。旧编号：F08。前置依赖：F002、F003、F004、F005、F006、F007。 |
| F009 冻结任务集、评测与失败分析 | 未开始 | [F009-evaluation-failure-analysis.md](../specs/F009-evaluation-failure-analysis.md) | 状态：阶段七已确认设计，未实现。优先级：P0。旧编号：F09。前置依赖：F005、F006、F008。 |
| F010 精简原生Skills与渐进披露 | 未开始 | [F010-native-skills.md](../specs/F010-native-skills.md) | 状态：阶段七已确认设计，未实现。优先级：P1。旧编号：F10。前置依赖：F004、F005、F006。 |
| F011 Python AST、符号检索与RepoMap | 未开始 | [F011-python-repomap.md](../specs/F011-python-repomap.md) | 状态：阶段七已确认设计，未实现。优先级：P1。旧编号：F11。前置依赖：F002、F004、F005、F006。 |
| F012 人工确认的长期Memory | 未开始 | [F012-confirmed-memory.md](../specs/F012-confirmed-memory.md) | 状态：阶段七已确认设计，未实现。优先级：P1。旧编号：F12。前置依赖：F003、F004、F005、F006、F008。 |

完整有向依赖见 [feature_dependencies](feature_dependencies.md)，不要将历史 F01—F17 编号当作当前开发顺序。
