# MendTrace

A coding agent harness for controlled repository repair with independent verification and traceable evidence.

MendTrace 仓库修复助手面向固定版本 Python 仓库的诊断、补丁生成与独立验证。**当前 0.1.0 为工程初始化版本：通用 Coding Agent 可用，受控修复工作流仍在规划中。**

## 当前能力

- 同步 Agent Loop、OpenAI-compatible 模型接入、流式输出及工具调用。
- 文件读写编辑、glob/grep、Shell、Todo、Plan 与工具审批。
- Session 保存/恢复/检索/比较/导出，文件检查点与 Undo。
- 上下文压缩、重试/fallback、usage 与已知价格估算。
- Hooks、MCP 工具/资源/提示词，以及上游子 Agent 机制。

以上为继承内核能力；新工程离线回归与真实模型验收的区别见 [进度](PROGRESS.md)。现有工具运行于宿主，通用 chat 只应操作可信目录；目标容器执行与任务策略尚未实现。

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

在本地 `.env` 填写可用模型、端点和 API Key，勿提交。优先级为 CLI 参数 → `MENDTRACE_*` → chat 兼容 `CORECODER_*` → 通用提供商变量 → 默认值。`MENDTRACE_HOME` 须在启动进程前设置，默认状态根为 `~/.mendtrace`，不会迁移 `~/.corecoder`。详细变量见 [.env.example](.env.example)。

## 快速开始

```powershell
.venv\Scripts\mendtrace.exe --help
.venv\Scripts\mendtrace.exe --version
.venv\Scripts\mendtrace.exe --demo
.venv\Scripts\python.exe -m mendtrace chat
```

`--demo` 使用脚本模型，保留临时演示文件；它不证明真实模型修复效果。真实 chat 会消耗所配置模型额度，应从可信任务目录运行。也可使用 `mendtrace -p "读取 README.md，说明项目当前能力"`；默认对修改操作保留审批。使用 `mendtrace --help` 查看 Session 等参数，REPL 输入 `/help` 查看交互命令。

典型用途：阅读可信仓库、解释测试失败、在人工审阅工具请求后编辑小范围代码。当前没有 `task`/独立验证 CLI，不能把模型的完成声明视为测试或修复成功。

## 测试与开发

```powershell
.venv\Scripts\python.exe scripts/verify.py
.venv\Scripts\python.exe -m pytest tests -q -ra
.venv\Scripts\python.exe -m ruff check mendtrace tests examples scripts
```

默认测试不依赖真实付费模型。完整构建/调试/聊天指令见 [开发流程](docs/development/workflow.md)，精确平台依赖记录见 [依赖说明](docs/development/dependencies.md)。

## 计划中的能力

F001—F009：结构化工具结果、Git 任务基线、SQLite 状态恢复、统一策略审批、证据报告、预算、Docker 执行、受控修复与独立验证、冻结评测。
F010—F012：精简 Skills Runtime、Python RepoMap、确认式 Memory。上述功能均未实现，项目开发 Skills 不等于产品 Skills Runtime。

范围、依赖与验收见 [PLANS](PLANS.md)、[规格索引](docs/development/task_index.md)、[贡献约定](CONTRIBUTING.md)。

## Acknowledgements / Credits

实际复用了 [CoreCoder](https://github.com/he-yufeng/CoreCoder) 0.23.0 的Agent内核及测试，保留原MIT版权与许可；新仓库从当前代码快照开始，原提交历史仅在本地备份。OpenHarness、mini-swe-agent、Trae Agent和Aider为设计参考，G0没有复制它们的实现。继承代码不声明为完全原创，个人增量与上游能力分列，见 [UPSTREAM](UPSTREAM.md)、[第三方说明](THIRD_PARTY_NOTICES.md)、[LICENSE](LICENSE)。
