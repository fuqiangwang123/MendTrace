# MendTrace

[![CI](https://github.com/fuqiangwang123/MendTrace/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/fuqiangwang123/MendTrace/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB)](pyproject.toml)
[![License MIT](https://img.shields.io/badge/License-MIT-238636)](LICENSE)

**一个能交付补丁和验证证据的终端代码助手。** MendTrace 可以在本机陪你读写代码，也可以针对 Python 仓库的一次 Git 提交复现故障、生成候选补丁，并在 Docker 中用预先指定的测试独立验收。

[快速开始](#快速开始) · [跑一次受控修复](docs/usage.md#5-第一次受控修复) · [架构](docs/architecture.md) · [安全边界](docs/security.md) · [中文手册](docs/usage.md)

## 一行补丁，怎样判断修好了

在内置练习 [SYN-D01](mendtrace/repair_demo.py) 中，`add(2, 3)` 返回了 `-1`。任务只允许修改 `src/app.py`，验收测试保持不变。

```diff
 def add(a, b):
-    return a - b
+    return a + b
```

独立验证器检查同一组测试。下面是这道练习的预期结果。

| 固定测试 | 原始提交 | 应用候选补丁后 |
| --- | --- | --- |
| 复现故障 · `add(2, 3) == 5` | 失败，得到 `-1` | 通过，得到 `5` |
| 检查回归 · `add(0, 0) == 0` | 通过 | 通过 |

**`verified` 只表示本次任务的固定测试和证据要求已满足。** 这道练习使用预设答案，方便复现执行过程，无法据此推断真实模型的修复成功率。

### 如何复核一次修复

1. **确认起点。** 在 `report.md` 查看任务、基线提交和验收结论。MendTrace 在独立 Git 工作区生成候选，按路径范围和审批限制写入。
2. **审阅改动。** 打开 `patch.diff` 逐行检查变更。是否将补丁合入自己的仓库由你决定。
3. **追溯结果。** 在 `result.json` 核对验证证据，按 `events.jsonl` 回看工具调用与审批，用 `manifest.json` 中的哈希检查导出文件。

## 快速开始

| 选择入口 | 运行位置与前提 | 你会看到什么 |
| --- | --- | --- |
| [离线演示](#安装并运行离线演示) · `mendtrace --demo` | 安装后无需模型密钥或 Docker | 临时目录中的 Fibonacci 程序和测试 |
| [受控修复](docs/usage.md#5-第一次受控修复) · `mendtrace demo repair` | 在源码根目录按手册构建 Linux 容器镜像，脚本模式无需密钥 | 上面的加法补丁和验证报告 |
| [代码对话](docs/usage.md#2-第一次真实对话) · `mendtrace chat` | [配置模型服务](docs/configuration.md)后进入可信项目 | 代码解释、修改计划和审批请求 |

> [!IMPORTANT]
> `chat` 的文件和 Shell 工具直接在本机运行。受控任务使用 Docker 执行和独立验收，Git 工作区本身不提供安全隔离。使用自己的仓库前，请先[指定提交、可写路径、镜像、验收测试和审批规则](docs/usage.md#6-准备和管理受控任务)。

### 安装并运行离线演示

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

## 常用命令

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

## 深入了解

- [完整中文操作手册](docs/usage.md)覆盖安装、每项功能的操作步骤、命令解释和预期结果。
- [模型配置参考](docs/configuration.md)、[评测说明](docs/evaluation.md)和[故障排查](docs/troubleshooting.md)供使用时查阅。
- [架构与接口](docs/architecture.md)、[安全边界](docs/security.md)和[贡献指南](CONTRIBUTING.md)面向需要进一步了解实现与验证的人。

## 项目来源与许可

MendTrace 基于 [CoreCoder 0.23.0](https://github.com/he-yufeng/CoreCoder) 开发，沿用其 Agent 循环、模型适配、文件与 Shell 工具、权限和会话机制。

MendTrace 新增了固定 Git 基线的任务约束、持久化与恢复、Docker 执行、独立验证和证据导出，以及固定题集评测、Python 索引与 RepoMap、Skills 和需人工确认的 Memory。

[MIT 许可证](LICENSE) · [上游版本与贡献边界](UPSTREAM.md) · [第三方声明](THIRD_PARTY_NOTICES.md)
