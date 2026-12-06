# MendTrace

MendTrace 是面向 Python Git 仓库的命令行代码助手，提供普通 Agent 对话，以及固定版本输入、授权补丁、Docker 执行和独立验证组成的受控修复流程。

## 能力与边界

- 同步 Agent Loop、Function Calling、流式输出、OpenAI-compatible API 和可选 LiteLLM。
- 文件读搜改、Shell、Plan、Hooks、MCP、多 Agent、Session 与文件 Checkpoint/Undo。
- 结构化工具结果与参数校验、精确路径权限和操作审批。
- 固定 Git 基线与独立任务工作区、SQLite 状态和有限恢复、事件及哈希工件报告。
- 共享请求/Token/上下文预算、容器资源限制、冻结测试和独立 Verifier。
- 合成评测、显式原生 Skills、Python AST/RepoMap、人工确认的长期 Memory。

普通 chat 在宿主上使用工具，只适用于可信目录。受控 task 必须具备可信 Docker Linux 镜像与验证规则，不回退宿主。脚本模型演示验证工程链路，不能代表真实模型修复率；当前没有通用真实仓库一键注册或生产可靠性承诺。

## 架构与技术栈

```mermaid
flowchart LR
    CLI --> Chat[chat / Agent Loop]
    Chat --> Host[宿主工具 / MCP / Hooks]
    CLI --> Task[TaskController]
    Task --> Agent[复用 Agent Loop]
    Agent --> Dispatch[校验 / 策略 / 审批]
    Dispatch --> Docker[Docker worker]
    Task --> Verify[独立 Verifier]
    Verify --> Docker
    Task --> DB[(SQLite / 事件 / 预算)]
    Verify --> Report[哈希工件 / 报告]
```

Python >=3.10、Git、SQLite、OpenAI SDK、Rich、jsonschema、PyYAML；Hatchling 构建。受控执行另需 Docker Linux；Windows Shell 工具需要 Git Bash。

## 安装和第一次运行

```powershell
git clone https://github.com/fuqiangwang123/MendTrace.git
cd MendTrace
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
.venv\Scripts\python.exe -m mendtrace --help
.venv\Scripts\python.exe -m mendtrace --demo
```

Linux/macOS 用 `.venv/bin/python` 替换解释器路径。离线 demo 使用已知答案脚本，不需要 API。激活环境后可直接使用 `mendtrace`。

真实 chat：在可信目标项目中配置被 Git 忽略的 `.env`，填入 `.env.example` 的 API Key、服务地址和实际可用模型，然后运行 `mendtrace chat` 或 `mendtrace -p "读取 README，解释入口"`。这会调用所配置服务并可能收费。按次审阅写入与命令审批；不要将密钥放进命令历史。[配置与优先级](docs/configuration.md)。

## 受控修复

```powershell
python scripts/build_executor.py --result-file .local/executor.json
mendtrace doctor
mendtrace task run --help
mendtrace demo repair --case SYN-D01 --scripted --image-id sha256:<实际镜像ID> --output <全新目录>
```

使用构建结果中的不可变镜像 ID。演示创建新的合成仓库；真实仓库需准备 TaskSpec、可信执行 Profile、冻结验证 Profile 与精确审批，见[操作手册](docs/usage.md)。执行器镜像不自动满足任意项目依赖。

## 命令与文档

| 入口 | 用途 |
|---|---|
| `mendtrace chat` / `--demo` | 真实对话 / 离线演示 |
| `mendtrace --list-sessions` / `--resume ID` | 会话列表 / 继续对话 |
| `mendtrace task --help` | validate、inspect、create、register、run、show、approvals、approve、cancel、resume、export、cleanup |
| `mendtrace doctor` | 执行环境诊断 |
| `mendtrace skills --help` | 显式来源的发现与加载 |
| `mendtrace memory --help` | 提案、人工确认、检索及治理 |
| `mendtrace eval --help` | scripted 评测、汇总与对照 |

[快速开始](docs/quickstart.md) · [操作手册](docs/usage.md) · [配置](docs/configuration.md) · [架构与接口](docs/architecture.md) · [安全边界](docs/security.md) · [评测](docs/evaluation.md) · [故障排查](docs/troubleshooting.md)

## 仓库与验证

`mendtrace/` 是产品实现，`tests/` 是产品测试，`examples/` 提供可运行示例，`docker/` 是执行器，`scripts/` 提供工程验证，`requirements/` 是环境约束，`evals/` 介绍内置评测数据。

```powershell
python scripts/verify.py --demo --short-temp
python -m build
python scripts/check_distribution.py
```

默认 pytest 排除付费 live 测试；Docker 测试需指定实际镜像。完整命令见 [CONTRIBUTING](CONTRIBUTING.md)。

## 许可与来源

MIT，保留 CoreCoder 0.23.0 的版权与继承内核来源；MendTrace 增量和设计参考见 [UPSTREAM](UPSTREAM.md)、[THIRD_PARTY_NOTICES](THIRD_PARTY_NOTICES.md) 和 [LICENSE](LICENSE)。
