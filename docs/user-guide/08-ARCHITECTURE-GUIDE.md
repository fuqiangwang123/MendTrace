# 架构与源码导航

MendTrace接收固定版本Python Git仓库和缺陷描述，提供诊断、受控补丁及独立测试证据。用于小仓库修复、Agent工程学习和开源展示；不承诺任意语言任意仓库自动修好，也不是多用户在线服务。普通聊天只生成文本；本项目把模型工具意图交给真实执行器，且以独立验证决定成功。与一般代码补全相比，重点在权限、冻结输入、持久状态和证据链。

技术栈：Python>=3.10、argparse CLI、OpenAI SDK/可选LiteLLM、jsonschema、PyYAML、SQLite、Git、Docker Linux、pytest/Ruff、Hatchling；无常驻Web服务。

```mermaid
flowchart TD
  CLI[cli.main] --> Chat[通用 chat / Agent.chat]
  Chat --> Host[宿主工具 / Hooks / MCP / Session]
  CLI --> Run[tasks.run_cli.main]
  Run --> C[TaskController.run]
  C --> V[Verifier.run_baseline]
  V --> Loop[原同步 Agent.chat]
  Loop --> B[BudgetedModelClient / SingleAttemptModel]
  Loop --> D[ToolDispatcher.dispatch]
  D --> P[策略 / 审批 / 参数与路径校验]
  P --> Docker[DockerBackend / worker]
  Loop --> Verify[Verifier 候选独立验证]
  Verify --> Report[ReportBuilder]
  C --> DB[(SQLite TaskStore)]
  D --> DB
  B --> DB
  DB --> Artifacts[哈希工件 / 脱敏事件 / 报告]
```

```mermaid
sequenceDiagram
  participant U as 用户/控制面
  participant T as TaskController
  participant A as Agent
  participant D as ToolDispatcher
  participant V as Verifier
  U->>T: TaskSpec + 固定SHA + Profiles + 明确API授权
  T->>V: 冻结基线测试，先复现失败
  T->>A: 缺陷文本 + 数据库任务事实 + 可选增强
  loop 有限轮数和请求预算
    A->>A: LLM返回ToolCall或文本
    A->>D: 工具名与JSON参数
    D->>D: schema/路径/审批/动作意图
    D-->>A: Docker实际ToolResult
  end
  T->>V: 允许范围内补丁
  V->>V: 新环境重建基线+补丁+冻结测试
  V-->>U: verified/失败/阻塞 + 独立证据
```

输入TaskSpec通过F002冻结SHA、范围、配置引用；F003保存状态；F001定义参数与结果；F004统一分发；F005收集事件与工件；F006对所有模型尝试计数、保留任务事实；F007执行动作；F008组织修复与Verifier；F009复用冻结8题测工程链；F010 Skills、F011 RepoMap、F012 Memory作为可选不可信上下文，不授予权限。

主要调用链：cli.main → tasks.run_cli.main → TaskController.run/_repair → Agent.chat/_exec_tool → BudgetedModelClient.chat / ToolDispatcher → DockerBackend；Verifier单独重建验证输入，ReportBuilder输出证据。SQLite是真源，Session是对话历史，二者不互相替代。只读索引由IndexService读取当前受控checkout并核对hash；AST是静态符号线索，不是动态调用图。

阅读顺序：先04案例，再 `tasks/run_cli.py`、`tasks/controller.py`、`agent.py`、`runtime/dispatcher.py`、`verification/verifier.py`；Python dataclass承载不可变契约，context manager管理SQLite短事务，finally释放资源。详述在 [各功能开发笔记](03-FUNCTION-MANUAL.md)。

限制：chat是宿主模式；受控只装配读/写/编辑/glob/grep与显式索引工具，没有任意交互Shell、默认MCP/Hook/子Agent；评测CLI仅scripted；终态任务不会从头重放；恢复只处理确认的只读范围，未知外部副作用不保证exactly-once。真实模型接入、usage和修复效果由你验证，软件测试不能代替。
[阅读入口](00-START-HERE.md) · [案例](04-HANDS-ON-LABS.md) · [记录表](05-ACCEPTANCE-CHECKLIST.md)
