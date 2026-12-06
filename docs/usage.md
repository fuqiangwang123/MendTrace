# MendTrace 中文使用手册

MendTrace 是一个在终端里使用的代码助手。日常可以让它读项目、定位代码、按审批改文件和运行测试。需要修复一个固定版本的 Python Git 仓库时，可以让它从该提交创建独立候选，再用 Docker 中预先指定的测试验收，交付补丁和报告。

第一次用先读第 1 节。想在自己的项目里提问，接着读第 2–4 节。想看一个失败测试怎样变成经验证的补丁，直接跳到第 5 节。

| 章节 | 你会学到什么 |
| --- | --- |
| [1. 安装并验证第一次演示](#1-安装并验证第一次演示) | 激活虚拟环境、离线演示、复跑测试 |
| [2. 第一次真实对话](#2-第一次真实对话) | 配置模型，在可信目录提问 |
| [3. 读代码、计划、编辑和撤销](#3-读代码计划编辑和撤销) | 审批工具、检查改动、体验 Hooks 和多 Agent |
| [4. 保存、导出和继续会话](#4-保存导出和继续会话) | 保存 ID、恢复或分叉对话 |
| [5. 第一次受控修复](#5-第一次受控修复) | 用 Docker 跑离线修复，阅读报告 |
| [6. 准备和管理受控任务](#6-准备和管理受控任务) | 创建任务、限定改动、管理审批与恢复 |
| [7. 索引、Skills、Memory 和 MCP](#7-索引skillsmemory-和-mcp) | 定位 Python 符号、加载指导、使用记忆和外部工具 |
| [8. 离线评测](#8-离线评测) | 跑合成题并比较两组结果 |

## 1. 安装并验证第一次演示

本手册使用 **PowerShell**。标为 PowerShell 的代码在系统终端执行，标为「MendTrace 对话」的内容在打开 `mendtrace chat` 后输入。

```powershell
python --version
git --version
```

预期分别显示 Python 3.10 或更高版本和 Git 的版本。Windows 上，Fibonacci 和 Plan 演示要执行 Shell 工具，因此还需要 Git Bash。安装依赖需要网络，离线演示运行时不需要模型 API Key 或 Docker。

首次下载时，在你想存放项目的目录运行下面的命令。已有仓库直接进入包含 `pyproject.toml` 和 `README.md` 的源码根目录，已有 `.venv` 则跳过创建环境。

```powershell
git clone https://github.com/fuqiangwang123/MendTrace.git
Set-Location MendTrace
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
mendtrace --version
mendtrace --demo
```

| 命令 | 含义与预期结果 |
| --- | --- |
| `git clone …` | 下载源码，生成 `MendTrace` 目录。 |
| `Set-Location MendTrace` | 进入源码根目录，等价于 `cd MendTrace`。 |
| `python -m venv .venv` | 创建项目专用 Python 环境，生成 `.venv`。 |
| `.\.venv\Scripts\Activate.ps1` | 让当前终端优先使用虚拟环境程序。提示符通常多出 `(.venv)`。 |
| `python -m pip install -e ".[dev]"` | 安装 MendTrace CLI 和演示所需的 pytest。`-e` 让命令直接使用当前目录的源码。 |
| `mendtrace --version` | 核对安装。本手册对应的版本显示 `mendtrace 0.1.0`。 |
| `mendtrace --demo` | 在新临时目录写 `fib.py` 和 `test_fib.py`，尝试调用 Shell 跑测试。终端会显示工具调用，以及 `workspace kept at` 后面的临时目录。 |

Linux/macOS 在源码根目录执行 `python3 -m venv .venv` 和 `source .venv/bin/activate`。后续的 `python`、`python -m pip` 和 `mendtrace` 用法相同，PowerShell 变量和路径操作按使用的 Shell 转写。

**下面的命令都假定当前终端已激活虚拟环境。** 切换目录后环境仍在，新开终端则重新激活。用 `python -c "import sys; print(sys.executable)"` 核对实际解释器。若 PowerShell 阻止执行激活脚本，可以开 Git Bash，在源码根目录执行 `source .venv/Scripts/activate`。[安装与命令排障](troubleshooting.md)

复制演示输出中 `workspace kept at` 后面的路径，替换第一行。`Push-Location` 暂时切到演示目录，`Get-ChildItem` 列出生成文件，`pytest` 执行测试，`Pop-Location` 回到原目录。

```powershell
Push-Location -LiteralPath '替换为演示打印的完整临时目录'
Get-ChildItem fib.py, test_fib.py
python -m pytest -q test_fib.py
Pop-Location
```

预期两个文件都存在，pytest 显示 `1 passed`。一个测试函数包含三条断言，分别覆盖 `fib(0)`、`fib(1)` 和 `fib(10)`。演示结束语来自固定脚本，验收看实际 pytest 输出。如果演示中的 Shell 调用报错，先检查 Git Bash 和路径，再手动复跑同一个测试。若终端显示的中文路径乱码，可用 `Get-ChildItem -LiteralPath ([System.IO.Path]::GetTempPath()) -Directory -Filter "mendtrace-demo-*" | Sort-Object LastWriteTime -Descending` 列出实际目录，按演示输出末尾的目录名确认。

## 2. 第一次真实对话

在当前终端进入你信任且有权操作的 Git 项目。MendTrace 的对话工具会在本机读取文件、写入和运行命令。向模型发送问题会连接你选择的服务，可能计费。

```powershell
Set-Location '替换为可信项目的绝对路径'
git status --short
git check-ignore -v -- .env
git ls-files -- .env
```

`git status` 显示已有改动。`git check-ignore` 应显示一条忽略规则，`git ls-files` 应无输出。缺少忽略规则时，可以手动把 `/.env` 加入该目标仓库的 `.git/info/exclude` 后重查。如果已有跟踪记录，先用本机环境变量提供凭据。

用编辑器创建或补充目标项目的 `.env`。下面的地址示范 OpenAI 接口，Key 和模型 ID 用账号实际可用的值替换。

```dotenv
MENDTRACE_API_KEY=replace-with-your-api-key
MENDTRACE_MODEL=replace-with-an-available-model
MENDTRACE_BASE_URL=https://api.openai.com/v1
MENDTRACE_PROVIDER=openai
MENDTRACE_MAX_TOKENS=1024
```

| 字段 | 填什么 |
| --- | --- |
| `MENDTRACE_API_KEY` | 对应服务的 API Key，只填在本机。 |
| `MENDTRACE_MODEL` | 该账号可用且支持工具调用的模型 ID。 |
| `MENDTRACE_BASE_URL` | 模型服务商给出的接口地址。 |
| `MENDTRACE_PROVIDER` | `openai` 使用 OpenAI SDK，也用于兼容服务。选择 `litellm` 时要先安装可选依赖。 |
| `MENDTRACE_MAX_TOKENS` | 普通对话单次生成的输出上限。整体用量还取决于输入长度和调用次数。 |

普通对话会查找当前或父目录的 `.env`，同名进程环境变量优先。其他服务的选项及受控任务配置见[配置参考](configuration.md)。

```powershell
mendtrace chat
```

看到 `You >` 后，在 **MendTrace 对话**中输入：

```text
读取当前项目的 README，告诉我项目做什么，以及文档指向的程序入口在哪里。只读取文件和解释。
```

终端可能显示读取工具名称、参数简写和逐段输出的回答。写入、Shell 和外部工具可能要求审批，具体取决于本地权限。只问一次时，在系统终端用 `-p` 传入完整问题，回答后退出。

```powershell
mendtrace -p "读取 README，列出项目的启动步骤。"
```

一次性模式没有交互审批人，适合只读请求。出现 `No API key found` 先核对目录、文件名和字段名。401/403 查凭据，404 查服务地址和模型，429 查速率限制和额度。

## 3. 读代码、计划、编辑和撤销

练习文件编辑前，先创建一个临时 Git 仓库和可供对照的提交。在已激活环境的终端执行：

```powershell
$chatLab = Join-Path ([System.IO.Path]::GetTempPath()) ("mendtrace-chat-" + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory -Path $chatLab | Out-Null
Push-Location -LiteralPath $chatLab
git init -q
'/.env' | Set-Content -Encoding ascii .git/info/exclude
@('def add(a, b):', '    return a + b') | Set-Content -Encoding ascii app.py
git add -- app.py
git -c user.name="MendTrace Demo" -c user.email="demo@example.invalid" commit -m "Add sample function"
```

`$chatLab` 指向新目录，`git init` 初始化 Git。两个 `Set-Content` 写入本地忽略规则和练习文件，最后两条命令提交基线。该提交应只包含 `app.py`。

按第 2 节为临时仓库配置模型并启动 `mendtrace chat`，逐条输入：

| 在 MendTrace 对话中输入 | 预期行为 |
| --- | --- |
| `/plan` | 进入 `You (plan) >`。允许只读工具，写入会被拒绝。 |
| `找到 add 的定义，读取代码并列出给它加一个文档字符串的计划。` | 模型可用搜索和读取工具定位 `app.py` 并展示计划。 |
| `approve` | 接受计划并回到执行模式。随后检查工具审批。`y` 允许一次，`n` 拒绝，`a` 会记住对该工具的允许。 |
| `/diff` | 列出本次会话改过的文件路径。 |
| `请运行 python -c "from app import add; assert add(2, 3) == 5" 检查行为。` | 审批 Shell 后在宿主运行断言，成功时该 Python 命令无输出。 |

退出后执行 `git diff -- app.py` 看实际新增的文档字符串。若想练习撤销，在退出前用 `/undo` 恢复上一条文件检查点。仅有一次文件修改时，撤销后 `git diff -- app.py` 应无输出。一次命令影响多个文件或已有外部副作用时，要逐一检查实际结果。最后在系统终端用 `Pop-Location` 返回之前的目录。

| MendTrace 对话命令 | 预期结果 |
| --- | --- |
| `/help` | 显示当前版本的交互命令。 |
| `/reset` | 清空本次对话上下文。 |
| `/model`、`/model 模型名` | 查看或切换模型，使用当前配置的服务。 |
| `/tokens` | 显示用量，具备价格信息时显示估算费用。 |
| `/compact` | 尝试压缩对话，展示前后 Token 估算值或无需压缩。摘要可能调用模型。 |
| `/plan`、`approve` | 进入计划模式、接受计划。 |
| `/diff`、`/undo` | 查看改动文件列表、恢复最近一个文件检查点。 |
| `/save`、`/sessions` | 保存或列出会话。 |
| `/exit` | 返回系统终端。 |

在 **MendTrace 源码根目录**，以下两条命令可以离线体验计划、Hooks 和多 Agent：

```powershell
python examples/plan_hooks_demo.py
python examples/multi_agent_demo.py
```

第一条展示 `PreToolUse` 和 `PostToolUse` 回调、计划阶段的 `refused` 提示、示范批准及后续编辑。Hooks 是工具前后的本机回调，日常聊天可在状态目录的 `hooks.json` 配置可信命令。第二条显示研究、实现和评审三份报告，后半段 `Dependent pipeline` 演示有依赖的执行顺序。


要在真实对话里体验多 Agent，可以输入“请分派两个子任务，一个找程序入口，一个找测试入口，最后汇总，两个子任务都只读取文件”。若模型选择 `agent` 工具，检查子任务范围并在提示中批准。你会看到每个子任务的结果和主助手的汇总，具体分派取决于模型选择。

### 配置一个 Hook

在单独的练习状态目录中创建 `hooks.json`。下面的前置 Hook 拒绝对话中的内置 `bash` 工具，可用于体验本机规则。已有配置时，在原有 `PreToolUse` 数组中添加条目。启动 `mendtrace chat` 前可以用进程环境变量 `MENDTRACE_HOME` 选用这个练习状态目录。

```json
{
  "PreToolUse": [
    {
      "matcher": "bash",
      "command": "echo Shell blocked by the practice hook >&2; exit 2"
    }
  ],
  "PostToolUse": []
}
```

`matcher` 填工具名，也可用 `*` 匹配所有工具。`command` 是在宿主运行的可信 Shell 片段，收到工具名和参数的 JSON 输入。前置 Hook 退出码 `2` 时拒绝工具并给模型返回错误原因。后置 Hook 在工具完成后观察结果，并收到 `tool_response`。启动对话后可请模型用 Shell 显示当前目录，若它调用 `bash`，应收到 `Blocked by hook: Shell blocked by the practice hook`。想离线验证具体行为，在源码根目录运行 `python -m pytest -q tests/test_hooks.py`。

## 4. 保存、导出和继续会话

在一段有至少两轮用户提问的对话中输入 `/save`，记下 `Session saved:` 后面的 ID，再输入 `/exit`。默认状态放在 `~/.mendtrace`。若启动前设置了 `MENDTRACE_HOME`，下面的命令要使用同一状态目录。

```powershell
mendtrace --list-sessions
mendtrace --list-sessions "README" --json
$sessionId = '替换为 Session saved 后面的 ID'
mendtrace --inspect-session $sessionId
mendtrace --export-session $sessionId
mendtrace --fork-session $sessionId --before-turn 2
$forkId = '替换为 Forked session 后面的新 ID'
mendtrace --compare-sessions $sessionId $forkId
mendtrace --resume $forkId
```

| 命令 | 含义与预期结果 |
| --- | --- |
| `--list-sessions` | 列出 ID、模型、日期和预览。可按关键词过滤，`--json` 改为结构化输出。 |
| `--inspect-session ID` | 显示消息数和保留的用户轮数。 |
| `--export-session ID` | 向标准输出写 Markdown 格式的可见用户和助手对话。对外分享前检查内容。 |
| `--fork-session ID --before-turn 2` | 以第 2 个保留用户轮之前的内容派生会话。轮次从 1 开始，第 2 轮本身被排除，原会话保留。 |
| `--compare-sessions LEFT RIGHT` | 显示两份历史共有多少条消息，以及各自还剩几条。 |
| `--resume ID` | 读取该会话进入交互界面，继续提问时连接模型。 |

其余会话操作可以离线使用。找不到会话时检查 `--list-sessions`、状态目录与实际 ID。分叉轮次不可用时先执行 `--inspect-session`。

## 5. 第一次受控修复

回到 **MendTrace 源码根目录**。启动 Docker 的 Linux 容器引擎。此练习使用合成仓库和固定脚本，模型 API Key 可以留空。首次构建镜像可能需要网络来下载基础镜像和依赖。

```powershell
mendtrace doctor
python -m pip install build
New-Item -ItemType Directory -Force .local | Out-Null
$runId = [guid]::NewGuid().ToString('N').Substring(0, 8)
$imageRecord = ".local/executor-$runId.json"
python scripts/build_executor.py --result-file $imageRecord
$imageId = (Get-Content -Raw $imageRecord | ConvertFrom-Json).image_id
mendtrace doctor --image-id $imageId
$repairOutput = ".local/repair-$runId"
mendtrace demo repair --case SYN-D01 --scripted --image-id $imageId --output $repairOutput
Get-Content -Raw "$repairOutput/report/report.md"
Get-Content -Raw "$repairOutput/report/patch.diff"
```

按段执行。若 `doctor` 或构建报错，先解决该步再往下。

| 步骤 | 命令含义与预期结果 |
| --- | --- |
| 看 Docker | `mendtrace doctor` 查询元数据，预期 `available: true`、`server_os: linux`。加入 `--image-id` 后应额外看到 `image_present: true`。 |
| 准备路径 | `New-Item` 创建本地输出目录，`$runId` 为本次练习生成编号，后续运行可使用不同路径。 |
| 构建镜像 | `pip install build` 安装构建工具，`build_executor.py --result-file` 将镜像信息写到指定 JSON。 |
| 读取 ID | `Get-Content -Raw` 读完整 JSON，`ConvertFrom-Json` 提取对象的 `image_id`。该值以 `sha256:` 开头。 |
| 执行修复 | `--case SYN-D01` 选择加法练习，`--scripted` 使用预设模型回答，`--image-id` 指定本地镜像，`--output` 保存本次结果。预期 `verdict: verified`。 |
| 核对产物 | 最后两条命令打开报告和差异，补丁应把 `return a - b` 改成 `return a + b`。 |

| 报告目录里的文件 | 看什么 |
| --- | --- |
| `report.md` | 人可读的任务、基线和验收结论。 |
| `patch.diff` | 候选文件的逐行差异，`-` 是原行，`+` 是候选行。 |
| `result.json` | 程序可读的结果和验证证据。 |
| `events.jsonl` | 每行一条事件，追踪模型、工具、审批等步骤。 |
| `manifest.json` | 导出文件及其哈希，供一致性检查。 |

初始实现应让一个目标测试失败、一个回归测试通过，候选补丁之后两项都应通过。可执行 `git -C "$repairOutput/source" status --short` 检查合成源仓库，`-C` 在给定目录执行 Git，预期没有未提交改动。

`verified` 表示固定测试与必要证据满足要求。`failed` 表示验收失败，`blocked` 表示条件不具备，`stopped` 或 `cancelled` 表示运行停止，`unknown` 表示无法确认执行或证据。脚本演示使用已知答案，便于检查执行流程。

新开终端后重新激活 `.venv` 并回到源码根目录。从 `.local` 找到确切的镜像记录和报告目录，按上面的读取方法恢复 `$imageId`。下一次执行要选新的输出路径。

## 6. 准备和管理受控任务

`demo repair` 把准备、修复和验收合在一次演示中。接下来使用同一种算术故障，亲自查看任务输入、SQLite 状态和审批。如果刚打开终端，先按第 5 节读取一个实际 `$imageId`。

### 建立一个可以反复练习的小仓库

在源码根目录运行：

```powershell
$labId = [guid]::NewGuid().ToString('N').Substring(0, 8)
$labRoot = Join-Path (Get-Location).Path ".local/lab-$labId"
$selection = python examples/hands-on/lab.py init --output $labRoot --image-id $imageId | ConvertFrom-Json
$taskId = $selection.task_id
$control = $selection.control
$managed = Join-Path $labRoot 'tasks'
$db = Join-Path $labRoot 'facts.sqlite'
$profiles = Join-Path $labRoot 'profiles.json'
$selection
```

`init` 选择 `$labRoot` 这个新目录，创建合成 Git 仓库、固定的任务、配置和已登记的处理状态。`--image-id` 将配置绑定到你的本地执行镜像。这里的 `ConvertFrom-Json` 只负责把打印出来的 JSON 变成可以用 `.task_id` 访问的对象。应看到 `task_id`、`source`、`base_commit`、`checkout` 和 `control`。`init --multi` 可创建两个业务缺陷的练习，单文件示例先用上面的命令。

| 位置 | 谁准备，里面有什么 |
| --- | --- |
| `$labRoot/source` | 练习脚本创建。它是带有固定提交的原始 Git 仓库。 |
| `$managed` | MendTrace 管理的候选工作区。`$selection.checkout` 给出具体副本。 |
| `$control/task.json` | TaskSpec。记录任务 ID、仓库身份、固定提交、缺陷文本、允许改动范围和保护测试。 |
| `$profiles` | 可信执行与验证配置。指定镜像、资源限制及可登记的命令。 |
| `$control/verification.json` | 冻结验收配置。记录真实测试 ID、预期失败项和受保护文件的哈希。 |
| `$control/approval.json` | 对具体原生写入的审批计划。绑定工具名、参数和写入前原文件的哈希。 |
| `$control/script.json` | 离线模型的预设回答和工具调用。 |
| `$db` | SQLite 数据库。记录任务状态、模型尝试、工具操作、审批及事件。 |
| `$control/selection.json` | 练习脚本写下的本次选择，可用于在新终端恢复变量。 |

验证输入并检查状态：

```powershell
mendtrace task inspect --repo $selection.source --commit $selection.base_commit
mendtrace task validate --spec "$control/task.json" --profiles $profiles
mendtrace task show --task-id $taskId --managed-root $managed --database $db
```

`inspect` 读出真实 `repository_id` 和 `base_commit`，并报告工作树是否有未提交变化。`validate` 核对任务 JSON 及引用的配置，它应返回 `input_hash` 和 `profiles_resolved: true`。`show` 用 ID 从你指定的数据库读取任务记录，预期能看到刚登记的任务状态。前两条不会运行修复。

### 执行脚本任务并导出报告

```powershell
$commonArgs = @('--managed-root', $managed, '--database', $db, '--profiles', $profiles)
mendtrace task run @commonArgs --task-id $taskId --verification-profile "$control/verification.json" --approval-plan "$control/approval.json" --script "$control/script.json" --output "$control/report"
mendtrace task show --task-id $taskId --managed-root $managed --database $db
mendtrace task approvals --task-id $taskId --database $db
mendtrace task export --task-id $taskId --managed-root $managed --database $db --artifact-root "$labRoot/artifacts" --output "$control/exported-report"
```

PowerShell 的 `@commonArgs` 把数组展开成三个参数及对应路径。`--task-id` 选择数据库里的任务，`--verification-profile` 提供独立验收规则，`--approval-plan` 提供具体写入许可，`--script` 让模型走离线回答，`--output` 要求新报告目录。预期第一次执行 `verdict: verified`。`show` 给出持久状态，`approvals` 列出持久审批记录及请求 ID。`export` 从 SQLite 和捕获目录生成另一份报告，预期返回导出路径与 `execution_started: false`。只想从当前候选生成补丁时，可以使用下面的命令：

```powershell
mendtrace task export --task-id $taskId --managed-root $managed --preview
```

`--preview` 在保存差异后将补丁打印到终端，最后输出路径和哈希。用于核对候选的实际文件变化，完整验收要读前一条命令导出的报告。

### 审批、停止、检查恢复和清理

```powershell
mendtrace task resume --task-id $taskId --managed-root $managed --database $db --inspect

$cancelSelection = python examples/hands-on/lab.py task --root $labRoot | ConvertFrom-Json
mendtrace task cancel --task-id $cancelSelection.task_id --database $db
mendtrace task show --task-id $cancelSelection.task_id --managed-root $managed --database $db
```

`resume --inspect` 只读取已有证据和恢复条件。刚刚 `verified` 的任务应报告 `already_terminal`。未知写入保持待核对状态。只有明确满足版本、候选哈希及 Docker 资源状态时才使用 `--retry-readonly` 确认原生读取的恢复条件，该操作自身不重跑模型或工具。

练习取消时，`lab.py task --root` 在同一套练习资料下登记另一个任务，返回新 ID。`cancel` 记录取消请求，`show` 用来读回状态。对于正在运行的真实任务，实际停止还取决于执行器到达检查点。

以下两条按实际需要单独执行。已获准的脚本练习可能没有待处理请求。只有 `approvals` 返回了待决请求，才从输出复制该 ID，并基于实际路径和参数作决定。

```powershell
$requestId = '替换为 approvals 返回的实际待决请求 ID'
mendtrace task approve --request-id $requestId --decision denied --database $db
```

`denied` 拒绝指定动作，`approved` 批准指定动作。预期返回所选结果及 `execution_started: false`。这条命令只记录决定。

清理只接受候选文件仍与基线一致的托管工作区。已修复的候选通常含改动，此时会显示 `dirty candidate retained; cleanup never forces deletion`，工作区和已导出的报告都会保留。用一个未执行过修复的新练习任务体验成功清理：

```powershell
$cleanupSelection = python examples/hands-on/lab.py task --root $labRoot | ConvertFrom-Json
mendtrace task cleanup --task-id $cleanupSelection.task_id --managed-root $managed
```

成功时输出 `state: CLEANED` 和 `artifacts_retained: true`。若还在使用候选工作区，先留着，等后续练习完成再清理。

新开终端可以从第 5 节找回镜像记录，再指定确切的 `selection.json`。下例用该文件重新声明本节的变量，不需要再次初始化仓库。

```powershell
$selectionFile = '替换为已保存的 selection.json 的绝对路径'
$selection = Get-Content -LiteralPath $selectionFile -Raw | ConvertFrom-Json
$labRoot = $selection.root
$taskId = $selection.task_id
$control = $selection.control
$managed = Join-Path $labRoot 'tasks'
$db = Join-Path $labRoot 'facts.sqlite'
$profiles = Join-Path $labRoot 'profiles.json'
$commonArgs = @('--managed-root', $managed, '--database', $db, '--profiles', $profiles)
$imageId = $selection.image_id
```

### 把练习迁移到自己的 Python 仓库

选择能够复现故障的 Git 提交，手工确定要验收的 pytest 用例，例如 `tests/test_app.py::test_bug` 和一个现有回归用例。先在可信环境核实该提交实际失败的是哪些用例。业务依赖要预装在符合 MendTrace worker 协议的可信镜像中。受控执行使用无网络容器。为新的任务建立位于**目标仓库和托管任务目录之外**的控制目录。

```powershell
$targetRepo = '替换为目标 Git 仓库的绝对路径'
$base = git -C $targetRepo rev-parse HEAD
git -C $targetRepo status --short
$targetInfo = mendtrace task inspect --repo $targetRepo --commit $base | ConvertFrom-Json
$targetInfo
$newRoot = Join-Path (Get-Location).Path (".local/task-" + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory -Path $newRoot | Out-Null
$newControl = Join-Path $newRoot 'control'
New-Item -ItemType Directory -Path $newControl | Out-Null
$newManaged = Join-Path $newRoot 'tasks'
$newDb = Join-Path $newRoot 'facts.sqlite'
```

在 **MendTrace 源码根目录**执行此段，若目标恰好是 MendTrace 自身，请把 `$newRoot` 换成仓库之外的私有新目录。`rev-parse HEAD` 读完整提交 ID，`inspect` 应返回仓库身份。如果工作树已有未提交修改，先选一个干净的目标检出，再生成任务。

在 `$newControl` 中使用编辑器创建 UTF-8 的 `task.json`。下面是最小示例，必须按自己的仓库信息替换 ID、提交、缺陷和路径。

```json
{
  "task_id": "repair-add-example",
  "source_type": "test_failure",
  "issue_snapshot": "定位加法失败，只修改 src/app.py，保留原测试。",
  "repository_id": "填 task inspect 输出的 repository_id",
  "base_commit": "填 task inspect 输出的完整 base_commit",
  "allowed_write_files": ["src/app.py"],
  "allowed_write_dirs": [],
  "protected_paths": ["tests"],
  "execution_profile_id": "exec",
  "verification_profile_id": "verify",
  "budget_limits": {"max_requests": 8, "max_rounds": 8, "max_output_tokens": 1024}
}
```

`source_type` 说明输入类型。`issue_snapshot` 是具体问题文本，可从 Issue、失败测试或 CI 日志整理。`allowed_write_files` 只给本任务要改的相对路径，`protected_paths` 指明不能改的测试。`budget_limits` 可限制请求数、轮次和输出长度。写入范围或基础输入变化时创建新任务。执行和验收配置的名字在下面使用 `exec`、`verify`。

```powershell
$targetImageId = $imageId
python -c "import json, sys; from mendtrace.execution.profiles import ExecutionProfile; from pathlib import Path; from dataclasses import asdict; path, image = sys.argv[1:]; Path(path).write_text(json.dumps({'execution': {'exec': asdict(ExecutionProfile('exec', image))}, 'verification': {'verify': asdict(ExecutionProfile('verify', image))}}, indent=2), encoding='utf-8')" "$newControl/profiles.json" $targetImageId
mendtrace task validate --spec "$newControl/task.json" --profiles "$newControl/profiles.json"
$created = mendtrace task create --spec "$newControl/task.json" --repo $targetRepo --profiles "$newControl/profiles.json" --managed-root $newManaged | ConvertFrom-Json
$newTaskId = $created.task_id
mendtrace task register --task-id $newTaskId --managed-root $newManaged --database $newDb
```

示例用 `$imageId` 建立执行与验证配置，目标有额外依赖时改用自己的可信镜像 ID。`validate` 校验输入。`create` 为固定提交创建独立工作区，返回 `checkout` 和 `execution_started: false`。`register` 将原始任务登记到 SQLite 中，数据库须位于候选工作区之外。

将下段保存到控制目录 `freeze.py`，把 `cases` 和 `expected_failures` 改成你的实际 pytest 用例 ID。`load_execution_profiles` 读取可信验证配置，`freeze_profile` 从 Git 基线冻结测试与保护文件，`asdict` 将结构转成可保存的 JSON。

```python
import json
import sys
from dataclasses import asdict
from pathlib import Path

from mendtrace.execution.profiles import load_execution_profiles
from mendtrace.repository.workspace import load_workspace
from mendtrace.verification.integrity import freeze_profile

managed, task_id, control = sys.argv[1:]
folder = Path(control)
handle = load_workspace(Path(managed), task_id)
execution = load_execution_profiles(folder / "profiles.json", kind="verification")["verify"]
cases = ["tests/test_app.py::test_bug", "tests/test_app.py::test_regression"]
expected_failures = ["tests/test_app.py::test_bug"]
profile = freeze_profile(handle, execution, cases, expected_failures)
with (folder / "verification.json").open("x", encoding="utf-8") as output:
    json.dump(asdict(profile), output, indent=2)
```

```powershell
python "$newControl/freeze.py" $newManaged $newTaskId $newControl
Get-Item "$newControl/verification.json"
```

预期创建一个新的 `verification.json`。用例 ID 指向冻结基线中的测试文件，`expected_failures` 列出运行前就已核实会失败的用例。仓库测试、允许范围和可信配置应与实际任务一致。

改动审批文件可以参照上一节生成的 `approval.json` 核对格式。它是一个批次数组，每个批次包含写入项，各项带 `tool_name`、`arguments` 和 `expected_before_sha256`。例如原生 `write_file` 参数是相对 `file_path` 和整份 `content`。先审阅具体内容，再批准；期待的文件前置哈希应取自候选目录中当前被批准操作所使用的真实文件字节。用 `Get-FileHash -Algorithm SHA256 -LiteralPath …` 可读本地文件哈希，JSON 中写小写。等效但参数不同的写入可能被拒绝。

真实模型路线需要模型 API Key。在 `$newControl/model.env` 中按[受控任务配置参考](configuration.md#受控修复配置)写配置，并明确选择一个模型。下面的命令会连接模型服务并可能计费。

```powershell
$model = '替换为实际可用的模型 ID'
mendtrace task run --task-id $newTaskId --managed-root $newManaged --database $newDb --profiles "$newControl/profiles.json" --verification-profile "$newControl/verification.json" --approval-plan "$newControl/approval.json" --allow-api --model $model --env-file "$newControl/model.env" --output "$newRoot/report"
```

`--allow-api` 开启真实模型调用，`--model` 可由进程 `MENDTRACE_MODEL` 提供，`--env-file` 显式指定可信配置文件。另一条离线路线使用 `--script`，需要提供预设回答文件。任务先复现基线，写入须匹配范围和审批，随后从干净基线加候选补丁独立验证。结果失败时先看 `verdict_reason`、审批和报告记录，再决定是否创建新任务。候选补丁由你复核和应用，MendTrace 不会自动向目标仓库提交、推送或合并。

## 7. 索引、Skills、Memory 和 MCP

前三项可以沿用第 6 节登记的练习仓库。若已经清理候选工作区，先用 `lab.py task --root $labRoot` 创建一个新的，按返回的 `selection.json` 取回任务 ID 与控制目录。

### Python 符号索引和 RepoMap

索引用于在固定任务的候选里查函数或类。RepoMap 从相关符号中挑出能放入给定 Token 预算的结构信息。两项在本地使用 Python AST，即从源代码解析出来的语法结构。以下命令不需要 Docker 或模型：

```powershell
mendtrace index build $taskId --managed-root $managed --database $db
mendtrace index symbols $taskId --managed-root $managed --database $db --query add --top-k 5
mendtrace index map $taskId --managed-root $managed --database $db --query add --token-budget 256
```

`build` 扫描任务工作区中的 Python 文件，输出缓存统计。`symbols --query add --top-k 5` 返回最多五个匹配，练习里的 `add` 应指向 `src/app.py` 和实际行号。`map` 输出预算内的结构文本，`256` 是 Token 预算。可加 `--scope src` 缩小范围。若源码有变化，索引根据当前文件重新核对。实际运行任务时，可在新任务的 `task run` 追加 `--index-tools --repo-map-tokens 256`，允许模型使用只读符号工具并获得相关结构。AST 反映静态定义，动态调用关系需要单独核对。

### Skills：按版本加载辅助说明

Skill 是一个有名称、描述和正文的指导文件。练习已经创建 `$labRoot/skills/diagnose/SKILL.md`。自建时按 `根目录/名称/SKILL.md` 放置文件，在开头用 YAML 写 `name` 与 `description`：

```markdown
---
name: diagnose
description: Diagnose a Python arithmetic bug
---

先读取业务源码及固定测试，再提出候选修复。
```

```powershell
$skillsRoot = Join-Path $labRoot 'skills'
$skillList = mendtrace skills --user-root $skillsRoot list | ConvertFrom-Json
$skillInfo = $skillList.skills | Where-Object qualified_name -eq 'user:diagnose'
mendtrace skills --user-root $skillsRoot show user:diagnose --expected-hash $skillInfo.content_hash
```

`--user-root` 显式指定查找根目录。`list` 只列元数据，预期 `body_loaded: false`。`show` 用限定名选择一项，返回 `body` 与内容哈希。`--expected-hash` 要求显示的版本与刚列出的一致。正文可以为模型提供上下文，本身不会执行脚本或授予工具权限。

运行一个确实选用该 Skill 的任务。`lab.py task --skill` 将引用写入新的 TaskSpec 并返回 `skill_selection`，所以要使用新的 `task_id` 和 `control`。

```powershell
$skillTask = python examples/hands-on/lab.py task --root $labRoot --skill | ConvertFrom-Json
$skillControl = $skillTask.control
mendtrace task run @commonArgs --task-id $skillTask.task_id --verification-profile "$skillControl/verification.json" --approval-plan "$skillControl/approval.json" --script "$skillControl/script.json" --skill $skillTask.skill_selection --skill-user-root $skillsRoot --output "$skillControl/report"
Select-String -LiteralPath "$skillControl/report/events.jsonl" -Pattern 'context.skill_loaded'
```

`--skill` 的值包含限定名和固定哈希，必须与任务引用一致。预期仍是 `verified`，可在事件里看到 `context.skill_loaded`。修改 Skill 后，旧哈希失配应被拒绝，应重新列出、审阅并为新版本准备任务。

### Memory：确认整份知识，再允许检索

Memory 存在已有的任务数据库中。先提出一条本地知识，经人审阅和确认后，才能按仓库与提交检索。单独管理 Memory 不连接模型，也不需要 Docker。

```powershell
$memo = Join-Path $labRoot 'knowledge.txt'
'add returns arithmetic addition. Keep the frozen tests unchanged.' | Set-Content -Encoding ascii $memo
$labInfo = Get-Content -Raw "$labRoot/lab.json" | ConvertFrom-Json
$entry = mendtrace memory --database $db propose --repository-id $labInfo.repository_id --commit $labInfo.base_commit --content-file $memo | ConvertFrom-Json
mendtrace memory --database $db show $entry.id
mendtrace memory --database $db search --repository-id $labInfo.repository_id --commit $labInfo.base_commit --query arithmetic
```

`propose` 返回 ID、当前修订号、内容哈希和 `proposed` 状态。`show` 显示内容供人工审阅。刚提案的条目不应出现在搜索结果中，使用新练习库时结果是 `[]`。

审阅后再执行：

```powershell
$confirmed = mendtrace memory --database $db confirm $entry.id --revision $entry.current_revision --content-hash $entry.content_hash --human-confirmed | ConvertFrom-Json
mendtrace memory --database $db search --repository-id $labInfo.repository_id --commit $labInfo.base_commit --query arithmetic
```

`confirm` 用人工标记、当前修订号和哈希确认正在审阅的那一版。预期条目是 `confirmed`，同仓库与版本的搜索可以命中。确实适用于整个仓库的知识可以在确认时添加 `--repository-scope`。

要体验在受控任务中召回它，冻结该确认版本的引用并显式传给任务：

```powershell
$memoryTask = python examples/hands-on/lab.py task --root $labRoot --memory-ref $confirmed.reference_id | ConvertFrom-Json
$memoryControl = $memoryTask.control
mendtrace task run @commonArgs --task-id $memoryTask.task_id --verification-profile "$memoryControl/verification.json" --approval-plan "$memoryControl/approval.json" --script "$memoryControl/script.json" --memory $confirmed.reference_id --output "$memoryControl/report"
Select-String -LiteralPath "$memoryControl/report/events.jsonl" -Pattern 'context.memory_loaded'
```

预期任务验收通过，并能找到 `context.memory_loaded` 事件。下面展示在**这份练习数据**上更新、禁用和删除。修改正文后，`update` 会产生新的待确认修订，需用新版哈希再次人工确认后才能检索。

```powershell
'add returns a sum. Reproduce the failure before editing.' | Set-Content -Encoding ascii $memo
$updated = mendtrace memory --database $db update $confirmed.id --revision $confirmed.current_revision --content-file $memo | ConvertFrom-Json
mendtrace memory --database $db disable $updated.id --revision $updated.current_revision
mendtrace memory --database $db delete $updated.id --revision $updated.current_revision
mendtrace memory --database $db cleanup
```

`disable` 禁止召回该条目，`delete` 删除条目内容并保留删除状态，已有导出或备份仍需单独管理。`cleanup` 处理到期条目。可用 `propose --expires-at` 指定 Unix 秒级过期时间。在自己的数据上执行前先用 `show` 核对 ID、内容和当前修订。

### MCP：让日常对话使用外部工具

MCP 服务器可以给普通对话添加工具。例如文件系统服务提供目录查询和文件操作。配置文件位于 `~/.mendtrace/mcp.json`。设置了 `MENDTRACE_HOME` 时使用该目录。已经有配置时在现有 `mcpServers` 中增加条目。

**本地 stdio** 通过标准输入和输出与子进程通信。文件系统示例需要 Node.js 和 `npx`，首次可能下载服务包。将下面的条目合并到状态目录中的 `mcp.json`，然后在可信练习目录启动，`"."` 代表从哪个目录打开 chat 就让服务访问哪个目录。

```json
{
  "mcpServers": {
    "fs": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-filesystem", "."]
    }
  }
}
```

**远端 HTTP** 使用服务商提供的 Streamable HTTP 地址，启用认证的服务需要填写实际认证头。下面是结构示例，域名和 Token 均为占位内容。

```json
{
  "mcpServers": {
    "remote": {
      "url": "https://your-mcp-server.example/mcp",
      "headers": {"Authorization": "Bearer YOUR_MCP_TOKEN"}
    }
  }
}
```

从预期目录用 `mendtrace chat` 启动，输入 `/mcp`，预计显示服务名、`alive` 和工具数量。如果服务启动失败，检查配置和依赖，再尝试 `/mcp reconnect fs` 或对应名称。然后可请求“用 fs 服务列出当前练习目录”，模型选择 MCP 时会显示 `mcp__fs__…` 的工具调用和相应审批。超时后先查看远端实际状态再决定是否重试。

无外部服务器或 API Key 时，在**源码根目录**运行 `python -m pytest -q tests/test_mcp_http.py tests/test_mcp_resources.py`，它用本机回环服务与测试夹具验证协议。服务的字段和边界见 [stdio 示例](../examples/mcp_filesystem.md) 与 [HTTP 示例](../examples/mcp_http.md)。

## 8. 离线评测

一次修复报告回答“这一份候选有没有通过”。评测回答“在这一组固定题目上，多少份候选通过，以及失败原因是什么”。下面跑一个算术合成题，再在同样输入条件下加一个 Skill 作为对照。模型回答来自本地脚本。

### 生成准入文件，再跑基线

在 **MendTrace 源码根目录**，确保第 5 节中的 `$imageId` 有效。以下命令使用可用的 Docker 引擎。

```powershell
$evalId = [guid]::NewGuid().ToString('N').Substring(0, 8)
$admissionRoot = ".local/admission-$evalId"
$baselineRun = ".local/eval-baseline-$evalId"
$enhancedRun = ".local/eval-skills-$evalId"
python -c "from pathlib import Path; import sys; from mendtrace.evaluation.admission import admit_tasks; from mendtrace.execution.doctor import DockerCLI; r = admit_tasks(Path(sys.argv[1]), sys.argv[2], DockerCLI(), case_ids=['SYN-D01']); print(r['eligible_case_ids'])" $admissionRoot $imageId
$admissionFile = Join-Path $admissionRoot 'admission.json'
mendtrace eval run --admission $admissionFile --output $baselineRun --model scripted --case SYN-D01
mendtrace eval summary $baselineRun
```

`admit_tasks` 是现有 Python API。它用已知标准补丁核对基线和题目本身，并写 `admission.json`，预期 `eligible_case_ids` 包含 `SYN-D01`。`eval run` 的 `--admission` 参数指向该文件，`--case` 固定本轮选择的题目，`--output` 保存运行记录。`summary` 从原始证据重新计算结果。本例预期 `denominator: 1`、`verified: 1`、`verified_rate: 1.0`。失败或缺失任务仍保留在固定分母里，可以查看 `states` 和 `failure_categories` 了解原因。

### 只增加一个 Skill，比较结果

先完成第 6 节来获得练习 Skill 根目录，从第 7 节的 `list` 获取具体哈希。也可以用下面两条命令重新获取同一文件的当前哈希。

```powershell
$skillsRoot = Join-Path $labRoot 'skills'
$skillList = mendtrace skills --user-root $skillsRoot list | ConvertFrom-Json
$skillInfo = $skillList.skills | Where-Object qualified_name -eq 'user:diagnose'
$skillPin = "$($skillInfo.qualified_name)@$($skillInfo.content_hash)"
mendtrace eval run --admission $admissionFile --output $enhancedRun --model scripted --case SYN-D01 --skill $skillPin --skill-user-root $skillsRoot
mendtrace eval compare $baselineRun $enhancedRun
```

对照使用同一个镜像、准入文件和题目次序，只有显式 Skill 发生变化。`compare` 返回 `baseline`、`enhanced` 和 `verified_rate_delta`。两次都使用固定答案时，正常可看到均通过、差值为零和 `real_model_effect_measured: false`。这个结果验证评测链路。真实模型的受控执行入口见第 6 节。更多数据集、指标及输出细节见[评测说明](evaluation.md)。

要复看以前的结果，回到源码根目录并激活环境，用原有的两个运行目录执行 `eval summary` 或 `eval compare`。重新准入或运行时使用新输出目录，保留旧证据。
