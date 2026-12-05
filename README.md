# MendTrace

A coding agent harness for controlled repository repair with independent verification and traceable evidence.

MendTrace 仓库修复助手面向固定版本 Python 仓库的诊断、补丁生成与独立验证。当前 0.1.0 持续开发版本已验收任务契约、结构化结果、SQLite 基础状态、权限、工件、上下文预算和 Docker 后端；受控修复与独立验证已完成验收；真实容器有限恢复也已完成验收，冻结合成评测与显式Skills已完成验收；Python索引/RepoMap已完成本地与远端集中验收，人工确认式Memory已实现。实时状态与证据以[唯一任务队列](docs/development/task_index.md)和[进度](PROGRESS.md)为准。

## 当前能力

- 同步 Agent Loop、OpenAI-compatible 模型接入、流式输出及工具调用。
- 文件读写编辑、glob/grep、Shell、Todo、Plan 与工具审批。
- Session 保存/恢复/检索/比较/导出，文件检查点与 Undo。
- 上下文压缩、重试/fallback、usage 与已知价格估算。
- Hooks、MCP 工具/资源/提示词，以及上游子 Agent 机制。

以上列表为继承内核能力。通用 `chat` 的宿主工具模式保留，只应操作可信目录；`task run` 经统一分发器与 Docker Linux 后端，缺环境或授权时阻塞，不回退宿主执行。新增能力与真实模型效果分开记录，不把软件测试或脚本演示当作真实模型修复率。

## 架构

```mermaid
flowchart LR
    CLI[CLI / chat] --> Agent[同步 Agent Loop]
    Agent --> Context[Context]
    Agent --> Model[LLM / 可选 LiteLLM]
    Agent --> Permission[Plan / Hooks / Permission]
    Permission --> Tools[Tools / MCP]
    Tools --> Host[宿主文件与进程]
    CLI --> Session[Session / Checkpoint]
    CLI --> Task[TaskController]
    Task --> Agent
    Task --> Verifier[固定基线与独立 Verifier]
    Task --> SQLite[(SQLite 任务/预算/审计)]
    Agent --> Dispatcher[受控 ToolDispatcher]
    Dispatcher --> Docker[无网络 Docker Linux]
    Verifier --> Docker
```

当前架构见 [architecture](docs/architecture.md)，计划架构见 [target architecture](docs/target_architecture.md)。

## 安装与配置

正式源码仓库为 [fuqiangwang123/MendTrace](https://github.com/fuqiangwang123/MendTrace)。

要求 Python >=3.10、Git；Windows Shell 工具使用 Git Bash。默认使用 pip、pytest、Ruff、Hatchling。

```powershell
git clone https://github.com/fuqiangwang123/MendTrace.git MendTrace
cd MendTrace
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
Copy-Item .env.example .env
```

Linux/macOS 使用 `.venv/bin/python`。

通用 `chat` 可使用本地 `.env`，勿提交密钥。chat 优先级为 CLI 参数 → `MENDTRACE_*` → 兼容 `CORECODER_*` → 通用提供商变量 → 默认值。受控 `task run` 只读取显式可信配置或进程 `MENDTRACE_*`，不搜索目标仓库 `.env`；模型 API 需要产品显式 `--allow-api`，离线开发验证不调用付费模型。`MENDTRACE_HOME` 须在启动进程前设置，默认 `~/.mendtrace`；详见 [.env.example](.env.example)。

## 日常使用

优先阅读[使用指南](docs/user-guide/USAGE.md)。普通chat进入可信目标项目即可；受控真实仓库需固定输入、可信镜像与冻结验证规则，当前没有一键导入任意仓库的CLI。L01–L12和合成仓库是开发者验收材料，不是日常使用前提。

## 快速开始

```powershell
.venv\Scripts\mendtrace.exe --help
.venv\Scripts\mendtrace.exe --version
.venv\Scripts\mendtrace.exe --demo
.venv\Scripts\python.exe -m mendtrace chat
```

`--demo` 使用脚本模型，保留临时演示文件；它不证明真实模型修复效果。真实 chat 会消耗所配置模型额度，应从可信任务目录运行。也可使用 `mendtrace -p "读取 README.md，说明项目当前能力"`；默认对修改操作保留审批。使用 `mendtrace --help` 查看 Session 等参数，REPL 输入 `/help` 查看交互命令。

受控任务入口为 `mendtrace task --help`、`mendtrace task run --help` 和 `mendtrace doctor`。已有固定执行镜像时，可运行离线合成闭环：

```powershell
mendtrace demo repair --case SYN-D01 --scripted --image-id sha256:<实际镜像ID> --output <新目录>
```

先用 `python scripts/build_executor.py --result-file <新文件>`构建可信镜像，取实际不可变 ID；不使用可变标签作为验证依据。演示只创建新的合成仓库，用已知标准补丁验证工程协议，不操作用户目标仓库 Git 历史或测量真实模型效果。需要实际 Docker Linux；构建、配置和当前范围见[F007 学习文档](docs/development/F007-docker.md)、[F008 学习文档](docs/development/F008-verification.md)。

## 测试与开发

```powershell
.venv\Scripts\python.exe scripts/verify.py
.venv\Scripts\python.exe -m pytest tests -q -ra
.venv\Scripts\python.exe -m ruff check mendtrace tests examples scripts
```

默认测试不依赖真实付费模型。完整构建/调试/聊天指令见 [开发流程](docs/development/workflow.md)，精确平台依赖记录见 [依赖说明](docs/development/dependencies.md)。

## 正式功能范围

F001—F009：结构化工具结果、Git 任务基线、SQLite 状态恢复、统一策略审批、证据报告、预算、Docker 执行、受控修复与独立验证、冻结评测。
F010：显式、hash绑定的产品Skills Runtime已验收。F011：Python AST、SQLite派生缓存、当前源码符号查询与预算内RepoMap已实现并通过完整验收，证据见唯一队列。F012：提案/人工确认、仓库及版本/TTL过滤、关键词检索、修订/禁用/清理/删除、来源核验和预算内显式召回，见[Memory说明](docs/development/F012-memory.md)。项目开发Skills与产品Skills Runtime分别管理。

范围、依赖与验收见 [PLANS](PLANS.md)、[规格索引](docs/development/task_index.md)、[贡献约定](CONTRIBUTING.md)。

## Acknowledgements / Credits

实际复用了 [CoreCoder](https://github.com/he-yufeng/CoreCoder) 0.23.0 的Agent内核及测试，保留原MIT版权与许可；新仓库从当前代码快照开始，原提交历史仅在本地备份。OpenHarness、mini-swe-agent、Trae Agent和Aider为设计参考，G0没有复制它们的实现。继承代码不声明为完全原创，项目增量与上游能力分列，见 [UPSTREAM](UPSTREAM.md)、[第三方说明](THIRD_PARTY_NOTICES.md)、[LICENSE](LICENSE)。

## 中文用户操作与人工验收

从[用户指南唯一入口](docs/user-guide/00-START-HERE.md)开始：安装、模型配置、12个体验案例、74子任务覆盖表与学习路线。真实模型操作仅由使用者亲自执行，所有人工验收状态初始均待验。

当前DeepSeek多轮工具体验请按[模型配置指南](docs/user-guide/02-MODEL-CONFIGURATION.md)显式设置 `MENDTRACE_THINKING_MODE=disabled`；受控模式不回传私有推理，不能仅改Base URL就保证默认思考协议可用。真实服务尚待使用者亲自验证。
