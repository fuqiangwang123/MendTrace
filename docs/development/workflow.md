# 开发、调试与聊天工作流

## 环境和验证

VS Code 打开 MendTrace 工程根目录。执行 Python: Select Interpreter，选择 `.venv/Scripts/python.exe`（Windows）或 `.venv/bin/python`。推荐扩展见 .vscode/extensions.json，已有扩展不用重复安装；Ruff 扩展仅推荐，未自动安装。

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]" build twine
.venv\Scripts\python.exe scripts/verify.py
.venv\Scripts\python.exe -m pytest tests -q -ra
.venv\Scripts\python.exe -m ruff check mendtrace tests examples scripts
.venv\Scripts\python.exe -m compileall -q mendtrace tests
.venv\Scripts\python.exe -m pip check
.venv\Scripts\python.exe -m build
.venv\Scripts\python.exe -m twine check dist/*
.venv\Scripts\python.exe scripts/check_distribution.py
```

scripts/verify.py 在导入前隔离进程 HOME/USERPROFILE/临时目录/模型配置，保存本地命令日志和 JUnit。tests/conftest.py 进一步隔离直接 pytest 的状态与 dotenv；这只是测试数据隔离，不是安全沙箱。默认排除 live marker。

真实 smoke 仅在用户明确授权费用后：配置 OPENAI_API_KEY、OPENAI_BASE_URL、MENDTRACE_SMOKE_MODEL，设置 MENDTRACE_LIVE_SMOKE=1，然后 `python -m pytest -m live tests/test_live_smoke.py -v`。不在聊天、参数、CI 或日志中显示密钥。

## VS Code 调试

F5 选择 CLI help、Offline demo 或 Live chat。Offline demo 使用脚本模型并保留临时工作区；Live chat 要自行配置 .env、在真实集成终端运行，会消耗 API 额度。共享调试配置不含 Key 或个人绝对路径。

建议断点：mendtrace/agent.py 的 Agent.chat（进入消息循环）、_exec_tool（调用前后）；mendtrace/llm.py 的 LLM.chat（请求/响应）；mendtrace/tools/read.py 的 ReadFileTool.execute（读取）；mendtrace/config.py 的 Config.from_env（不要在共享屏幕展开 api_key）。用 Step Into 观察 user → assistant tool_calls → tool → assistant 消息关系。

## 功能开发与验收

从规格开始，先确认边界和最小修改。确定性模块使用 RED → GREEN → REFACTOR → 回归验证；不强制文档/机械迁移先写失败测试。完成后检查 git diff、规格一致性、安全边界、异常、测试和无关修改，重要功能使用独立 Review 聊天。解释原理、输入输出、调用链、Python 知识、断点、手动体验及限制，更新 PROGRESS.md 和必要 ADR。用户验收后再单独授权提交/推送。

VS Code Source Control 查看 Changes 和逐文件 Diff；终端使用 `git status --short --branch`、`git diff --stat`、`git diff`。不自动暂存、提交、合并或推送。

## 新聊天通用指令

一个主要功能一个聊天；同一功能子任务继续原聊天，重要审查另开聊天。不要同时在同一目录并行修改冲突功能，Worktree 只在确有需要时使用。

- 设计：`先读 AGENTS.md、PROGRESS.md、PLANS.md 和 F001 规格，在 Plan 模式制定该功能最小设计，不修改源码。`
- 实现：`$feature-development 按已确认的 F001 方案实现，只完成本功能；不要 commit/push。`
- 续做：`$project-handoff 恢复当前功能的未完成子任务，先核对 Git 与最近测试，再继续授权范围。`
- 讲解：`$source-code-tutor 讲解当前模块的输入输出、数据流、Python 语法和断点；不改源码。`
- 审查：`$project-code-review 对当前 Diff 与对应规格独立只读审查，给出路径、行号和严重程度。`
- 修复：`根据此错误复现并修复指定 Bug，先核对边界，补必要回归，不做其他功能。`
- 验证：`$agent-evaluation 执行当前功能离线测试；真实 API 仅提出预算和方案，不直接调用。`
- 提交：`检查候选文件、Diff、密钥扫描和测试，展示提交/推送计划；我确认后再执行。`
- 交接：`$project-handoff 更新真实进度并生成下一聊天最小上下文，保留未解决问题。`

项目 Skills 按官方仓库级 .agents/skills 机制加载；CLI/IDE 用 `$skill-name` 或 /skills。若当前客户端未显示，重启后再核对；文件校验通过不代表客户端已实际发现。参考：https://learn.chatgpt.com/docs/build-skills 。
