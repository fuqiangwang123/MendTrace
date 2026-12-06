# MendTrace

MendTrace 是一个在终端里使用的代码助手。你可以让它读取和解释项目、按审批修改文件、运行命令。它还可以对 Python Git 仓库的某个固定提交做受控修复。

例如，`add(2, 3)` 应该返回 `5`，代码却写成了减法。MendTrace 可以先复现失败，在独立工作区生成候选补丁，再用预先指定的测试重新验证，最后交付补丁和报告。你可以检查它改了哪里、哪些测试通过，以及为什么得出这个结论。

## 选择怎么用

| 我想做什么 | 从哪里运行 | 模型 API Key | Docker |
| --- | --- | --- | --- |
| **离线体验**，看看助手怎样写代码和运行测试 | MendTrace 源码根目录，运行 `mendtrace --demo` | 无需 | 无需 |
| **日常代码对话**，读项目、找代码、改文件 | 进入自己信任的项目，运行 `mendtrace chat` | 需要配置模型服务 | 无需 |
| **受控修复**，拿到经独立测试的补丁和报告 | 先在 MendTrace 根目录做合成练习，再准备自己的 Python Git 仓库 | 脚本练习无需，真实模型需要 | 需要 Linux 容器引擎 |

普通对话的文件和命令工具运行在本机，请在可信目录使用。用自己的仓库做受控修复时，需要指定 Git 提交、允许改动的文件、执行镜像、验收测试和精确审批。第一次推荐跑下面的离线演示，再做手册中的 Docker 修复练习。

## 安装并跑第一次演示

准备 Python 3.10 或更高版本和 Git。Windows 上运行带 Shell 的演示需要 Git Bash。

**Windows PowerShell**

```powershell
git clone https://github.com/fuqiangwang123/MendTrace.git
Set-Location MendTrace
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
mendtrace --version
mendtrace --demo
```

**Linux / macOS**

```bash
git clone https://github.com/fuqiangwang123/MendTrace.git
cd MendTrace
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
mendtrace --version
mendtrace --demo
```

已有源码目录就直接进入，已有虚拟环境就从激活开始。后续命令都假定当前终端已激活 `.venv`。`--version` 显示版本，`--demo` 在临时目录里写入 Fibonacci 程序和测试，最后打印 `workspace kept at` 以及生成文件的位置。手册会带你在该目录重新运行测试，核对实际结果。[逐条命令说明与预期结果](docs/usage.md#1-安装并验证第一次演示)

## 功能一览

| 功能 | 能用来做什么 | 入口 |
| --- | --- | --- |
| 代码对话 | 读取与搜索代码、定位入口、审批编辑和命令 | `mendtrace chat`、`mendtrace -p "问题"` |
| 计划和撤销 | 先审阅计划，再批准执行。查看改过的文件，恢复最近一次文件修改 | 对话中输入 `/plan`、`approve`、`/diff`、`/undo` |
| 会话 | 保存、列出、查看、导出、分叉、比较和继续对话 | 对话中输入 `/save`，终端执行 `mendtrace --list-sessions` 等 |
| 扩展工具 | 在对话中接入 MCP、使用 Hooks 或把子任务分给多个 Agent | `/mcp` 和源码仓库中的离线示例 |
| 受控修复 | 在固定 Git 基线上创建候选，限制可写路径，在 Docker 中独立验收 | `mendtrace demo repair`、`mendtrace task run` |
| 任务与证据 | 查看任务状态和审批，导出补丁与验证报告，检查恢复条件 | `mendtrace task --help` |
| Python 索引与 RepoMap | 定位函数、类和文件行号，按预算提取相关代码结构 | `mendtrace index` |
| Skills 和 Memory | 加载固定版本的项目指导，管理人工确认的仓库知识 | `mendtrace skills`、`mendtrace memory` |
| 合成评测 | 在固定题集上重复运行脚本修复，汇总和比较结果 | `mendtrace eval` |

## 文档

- [完整中文操作手册](docs/usage.md)覆盖安装、每项功能的操作步骤、命令解释和预期结果。
- [模型配置参考](docs/configuration.md)、[评测说明](docs/evaluation.md)和[故障排查](docs/troubleshooting.md)供使用时查阅。
- [架构与接口](docs/architecture.md)、[安全边界](docs/security.md)和[贡献指南](CONTRIBUTING.md)面向需要进一步了解实现与验证的人。

使用 [MIT 许可证](LICENSE)。CoreCoder 原作者与继承代码的来源见 [UPSTREAM](UPSTREAM.md) 和[第三方声明](THIRD_PARTY_NOTICES.md)。
