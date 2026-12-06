# 使用 MendTrace

MendTrace是命令行代码助手，提供普通chat和受控修复两条不同路线。例如：解释一个可信Python项目里的函数，可以先用chat；对一个固定提交里的失败测试提出补丁，并要求独立验证，则使用受控task。

输入是需求、代码及允许范围；输出可能是解释、候选修改、差异和验证报告。模型回复不是执行证据，verified也不保证不存在其他缺陷。当前没有真实模型修复率或生产服务可靠性承诺。

## 首次安装（MendTrace源码根目录）

需要Python>=3.10和Git；受控模式另需Docker Desktop Linux engine，chat的Shell在Windows需要Git Bash。

先在编辑器确认当前目录同时包含 `pyproject.toml`、`README.md`、`mendtrace/` 和 `scripts/`，这才是源码根目录。下列准备只做一次；缺文件时先回到正确目录。

```powershell
python -m venv .venv
```

目的：创建项目独立环境。预期出现 `.venv/Scripts/python.exe`；已有环境不重建。失败先检查 Python 版本、当前目录和权限。

接着在同一源码根目录安装 CLI 及开发依赖，首次可能下载依赖，需要网络但不需要模型 API：

```powershell
.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

预期安装成功。失败先查 Python 版本、网络和依赖，不关闭安全检查。每次新终端可在源码根目录执行 `.venv\Scripts\Activate.ps1` 激活，预期提示符出现环境标记；若激活受策略限制，直接调用该环境中 `mendtrace.exe` 的完整路径，例如 `& 'C:\work\MendTrace\.venv\Scripts\mendtrace.exe' chat`（替换成自己的安装路径），不修改系统策略。

## 日常路线A：普通chat

**每个可信目标项目：**在编辑器手动创建或编辑该目标项目根目录的`.env`，不是必须位于MendTrace源码中。先确认该目标仓库会忽略此文件，并且没有跟踪它；已有配置不要覆盖。Key只在本机填写，不能发到聊天或截图。

```dotenv
MENDTRACE_API_KEY=replace-with-your-api-key
MENDTRACE_BASE_URL=https://api.deepseek.com
MENDTRACE_MODEL=replace-with-an-available-model
MENDTRACE_PROVIDER=openai
MENDTRACE_THINKING_MODE=disabled
MENDTRACE_MAX_TOKENS=1024
```

填自己的有效Key与可用模型名。DeepSeek按当前适配使用disabled；换到不接受thinking扩展的服务应去掉该项。只有兼容接入条件，真实效果仍未测。进程变量优先于.env，chat还兼容CORECODER_*与提供商通用变量；不输出变量全集。chat会在当前/父目录找.env，因此只能进入可信目录。

在**目标项目根目录**确认忽略/跟踪状态：

```powershell
git check-ignore -v .env
git ls-files -- .env
```

预期前一条显示忽略规则、后一条无输出；否则先停止提交和推送并处理配置保护。忽略规则不保护已经跟踪的文件。

每次启动，进入你要分析的可信项目，执行已安装CLI：

```powershell
mendtrace chat
```

这一步会使用模型API，可能收费。先输入“读取README并解释项目入口，不改文件、不执行Shell”；查看真实工具调用和文件内容。需要修改时逐次审阅审批，检查路径、命令和影响，拒绝意外操作，不用--yes全局放权。最后自己查看git diff和实际测试，不能只听模型说完成。

用/help看交互命令，/tokens看记录的用量，/save保留会话，/exit正常退出；Ctrl+C中断后检查文件是否有部分修改。/undo是文件检查点能力，不是仓库级事务回滚。API失败先核对Key存在性、模型、Base URL、网络与余额，不自动充值或无限重试。

**普通chat不具有受控task的Docker/Verifier隔离。**它可使用宿主MCP、Hooks和子Agent等继承能力，但这些不是受控修复默认装配。

## 路线B：真实仓库受控修复

适合固定Git版本的Python仓库。工作副本与原仓库分开，文件工具经路径/参数/批准检查，执行在可信固定Docker镜像中；独立Verifier用冻结测试判断候选。原仓库不自动commit/push/merge。

**当前准备成本必须明确：**没有一个“输入任意路径就自动注册完整真实仓库验证”的入口。CLI已有validate/inspect/create/register/run，但使用者仍需准备可信执行Profile、精确测试node ID、预期基线失败集合及精确写入意图。基础镜像包含MendTrace和pytest，并不会自动为任意目标项目安装依赖；复杂依赖需要先构建并审查满足worker契约的可信镜像。这些不是靠模型一句话生成就能信任的配置。

每个新任务需要：

1. 确定干净的源Git仓库、完整40位commit、缺陷描述；dirty处理必须明确，不覆盖已有修改。
2. 准备TaskSpec，列允许写入的业务文件/目录及保护测试，指定有限预算；固定输入后不直接改JSON。
3. 在源仓库/任务目录之外准备可信执行Profile，绑定实际不可变镜像ID，登记验证Profile ID。
4. 使用task create建立独立工作区，再task register登记数据库。用verification.integrity.freeze_profile现有Python接口冻结固定测试、基线失败、runner/config/保护资产hash；当前没有对应的一键产品CLI，参照[架构与接口](architecture.md)和[既有合成演示](../mendtrace/repair_demo.py)理解这一步。
5. 逐项审阅精确approval-plan；批准工具名、路径、参数与前置hash，不是一次允许所有写入。模型采用等价但不匹配的写法仍会被拒。
6. 用task run显式指定任务、状态库、执行/验证规则、新报告目录与模型授权；报告、diff和独立测试联合判断。

先查看实际入口，不发模型请求：

```powershell
mendtrace task --help
mendtrace task run --help
```

预期看到上述命令及必需参数；找不到命令先确认安装版本。不要复制虚构的task init或repair arbitrary命令。

**文件配置：**建议手动编辑控制面私有目录中的`model.env`；准确路径由你保存在任务准备记录中，必须在源仓库和托管任务目录之外。字段与上文一致。run必须传`--env-file`的实际绝对路径，并同时给`--model`；它在读文件前检查模型参数，只传env-file不够。优先级是CLI模型覆盖 > 进程MENDTRACE_* > 显式文件 > 默认。受控run不搜索目标.env，MAX_TOKENS不控制受控输出，后者来自TaskSpec预算。

启动必须显式--allow-api才走真实模型，可能收费；--script则走离线脚本，不能同时传env-file/model。执行时先复现基线，再生成允许补丁并独立验证。状态检查、批准查看、导出和取消入口见[操作参考](usage.md)，但其中实验变量不是日常使用的隐藏全局状态。

**可靠恢复：**每个任务保存一份本地记录，列task-id、managed-root、database、profiles、verification-profile、approval-plan、env-file、报告目录和启动命令（不含Key）。重开终端后按记录传完整路径，不依赖旧PowerShell变量。终态任务不自动重开；unknown动作不能盲目重放，resume --inspect只检查。已运行输出目录不覆盖。

### 每个任务的常用检查

以下入口都使用你记录的实际 task-id、managed-root 和 database；没有隐藏的终端变量。先用 `mendtrace task show --help` 查看参数，预期有上述身份选项；找不到命令先核对安装，**没有 `task status` 命令**。

| 操作 | 目的、预期与异常处理 |
|---|---|
| task show（带 database） | 看持久任务状态；应匹配记录的 task-id/input_hash。任务不存在时检查数据库和托管根，不新建同名任务覆盖 |
| task approvals | 看待决审批与规范化操作；检查路径、参数、前置 hash。可用 task approve 对指定 request-id 作 approved/denied 决定，它不自动启动执行 |
| task export | 保留 patch 或新报告；完整报告另需 output/artifact-root/database。新目录中应有报告清单，失败时查工件路径/hash，不覆盖旧报告 |
| task cancel | 将取消请求持久化，执行器在检查点停止并清理；再用 show 和资源证据确认，不把收到标记当全部进程已立即退出 |
| task resume --inspect | 只观察恢复条件，不发模型请求；unknown 写入不重放。有限 retry-readonly 需要额外版本/hash 条件，不作日常自动重试 |

报告里的 verified 表示固定独立验证与证据要求满足；stopped 表示预算、取消或明确停止，不能当修复成功；unknown 表示执行或证据无法确认。patch 是候选差异，测试结果只覆盖冻结的测试集。保留报告、脱敏错误和实际 diff 供排障，不把模型口头回复当完成标准。


## Session、Plan、Hooks 与多 Agent

`mendtrace --list-sessions [关键词] [--json]` 离线列会话；`--inspect-session ID` 看元数据，`--export-session ID` 导出可见对话，`--fork-session ID --before-turn N` 派生会话，`--compare-sessions LEFT RIGHT` 比较历史。`--resume ID` 继续对话会调用模型。导出可能包含用户内容，文件 Undo 不是 Git 回滚。

REPL 使用 `/help` 查看实际交互命令，`/plan` 切换计划模式，`/undo` 恢复文件检查点。Hooks、子 Agent 和 MCP 在普通 chat 中可能启动宿主进程，只装配可信配置。离线示例：

```powershell
python examples/plan_hooks_demo.py
python examples/multi_agent_demo.py
```

[MCP 文件系统](../examples/mcp_filesystem.md) · [MCP HTTP](../examples/mcp_http.md)。MCP 需实际服务，示例占位 URL 不可直接连接；本地协议测试不调用模型。

## 原生 Skills

```powershell
mendtrace skills --user-root <显式登记目录> list
mendtrace skills --user-root <显式登记目录> show user:diagnose --expected-hash <列表中的content_hash>
```

来源根中每个 Skill 使用 `name/SKILL.md`，头部仅含字符串 name、description，正文是不可信指导。加载不执行同目录脚本。受控任务须将 reference_id 冻结进 TaskSpec.skill_refs，再以 `task run --skill user:diagnose@<hash> --skill-user-root <根>` 显式绑定版本。陈旧哈希、链接和越界资源拒绝；Skill 不授予权限。

## Memory

```powershell
mendtrace memory --database <私有SQLite路径> propose --repository-id <仓库ID> --commit <40位提交> --content-file <文本文件>
mendtrace memory --database <私有SQLite路径> show <entry_id>
mendtrace memory --database <私有SQLite路径> confirm <entry_id> --revision <当前修订> --content-hash <当前hash> --human-confirmed
mendtrace memory --database <私有SQLite路径> search --repository-id <仓库ID> --commit <提交> --query <关键词>
```

先提案、人工审阅再确认；默认按版本过滤，可在确认时明确 repository-scope。revise、disable、delete 需要当前 revision，cleanup 清理过期项。检索受仓库、版本、TTL 及状态约束，没有向量检索或自动永久写入。受控任务需冻结 memory_refs，再 `--memory <固定引用>` 显式召回；内容不授予权限。

## AST、RepoMap、预算与证据

`task run --index-tools` 显式启用 Python 符号只读工具，`--repo-map-tokens <正整数>` 分配可选地图预算，默认零。索引是派生缓存，随当前源哈希失效，不是精确动态调用图。Skills、Memory 与 RepoMap 共同受上下文预算约束。

结构化结果提供 status/data/error 等字段，模型可见文本由渲染器生成；错误字符串不能充当成功判据。SQLite 保存任务、动作、审批、事件和模型尝试；报告包含候选补丁及哈希工件。大输出有截断与额度边界，缺关键证据不能判 verified。请求、重试、fallback 与摘要共享有限预算，未知价格或 usage 不作为精确费用保证。

## 离线受控示例

[合成任务准备工具](../examples/hands-on/README.md) 可离线建立 TaskSpec、执行/验证 Profile、审批和脚本；真实运行仍需 Docker。评测入口及固定分母见[评测](evaluation.md)。
