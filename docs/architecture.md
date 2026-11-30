# MendTrace 当前实际架构

状态：G0 命名迁移，核心执行行为继承固定 CoreCoder 基线。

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


## 输入输出、调用与数据流

CLI 参数或 REPL 文本进入 Config → Agent.chat → ContextManager → LLM.chat。模型返回文本或 tool_calls；Agent 根据工具名分发，经过既有 Hook/Plan/Permission 后调用 Tool.execute，将文本工具结果带回消息历史。流式回调负责展示；Session 归档对话，Checkpoint 保存文件字节。多工具调用沿用线程池。

例如脚本模型 Demo：用户任务 → write_file 写 fib.py → write_file 写测试 → Bash 执行 pytest → 工具文本返回 → 最终回复。脚本回复不是测试成功证据，须检查真实输出或另跑生成的测试。

## 配置和持久化

新增 paths.state_home() 统一选择启动环境中的 MENDTRACE_HOME 或 ~/.mendtrace；各模块常量在 import 时求值。Config.from_env 仅服务既有 chat，按新品牌变量、旧品牌兼容变量、提供商变量解析。CLI 显式参数优先。

MCP 协议和工具 Schema 保留，仅客户端身份与配置文件路径改名。现有 MCP、Hooks 是用户显式配置的宿主扩展，不是目标任务隔离机制。

## 还没有的边界

尚无 TaskController、ToolResult 结构化结果、统一任务 Dispatcher、SQLite 任务真源、Docker 后端、独立 Verifier、产品 Skills/RepoMap/Memory。源码包中不建立这些空模块。目标见 target_architecture.md，规格见 specs/。
