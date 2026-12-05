# Windows 11 / PowerShell 快速入门

> 本文是可选的开发者功能验收参考。日常使用先读[使用路线](USAGE.md)，模拟仓库不是前置条件。此模板未记录任何使用者的通过结果；自动化和脚本不替代真实模型体验，案例也不是每位使用者的发布前必做流程。

本手册按 PowerShell 7 验证（`$PSVersionTable.PSVersion` 查看版本）；Windows PowerShell 5.1 的文本编码行为不同。`PYTHONUTF8`只设置当前进程，不改系统环境。所有代码块默认在项目根目录执行。命令失败先停止该步骤，读取错误；不依靠修改系统 ExecutionPolicy 解决激活问题。

## 环境与安装

目的：确认 Python >=3.10、Git 可用。受控运行另需 Docker Desktop Linux engine；通用 chat 的 Shell 需要 Git Bash。Python 3.11 是当前本地环境，不要求你换系统 Python。

```powershell
Set-Location (git rev-parse --show-toplevel)
$env:PYTHONUTF8 = '1'
python --version
git --version
docker version
```

预期：前两条显示版本，Docker 同时显示 Client/Server；只有 Client 不代表执行面可用。Python 不存在时安装自己的 Python，Git 不存在则安装 Git；Docker 不可用时仍可做 L01/L02；已有夹具可继续Skills/Memory离线管理。首次准备本手册统一夹具需先取得真实镜像ID，L03按完整环境准备后操作；不能验收受控修复。不要使用宿主回退。

已有 `.venv` 时直接使用其中解释器。首次安装且不存在该目录时：

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
.venv\Scripts\python.exe -m pip check
.venv\Scripts\python.exe -m mendtrace --help
.venv\Scripts\python.exe -m mendtrace --version
```

预期：pip check 显示无损坏依赖，版本0.1.0，help列出 task/chat 等入口。安装失败先查Python版本、代理/证书和依赖错误，不关闭TLS验证。可选激活 `.\.venv\Scripts\Activate.ps1`；策略禁止时继续使用上述完整解释器路径，无需改全局设置。

## 离线第一次运行

```powershell
.venv\Scripts\python.exe -m mendtrace --demo
```

预期：脚本模型读改测演示，打印保留的临时目录；不要求API Key。成功证明内核流程可运行，尚未证明真实模型、Docker或独立Verifier。程序结束回到PowerShell；普通退出后可以重新执行。交互chat用 `/exit`，运行中用Ctrl+C，检查是否已保存状态后再决定重跑。

## 私有状态与模型配置

在进程启动前设置独立状态目录；首次实际写入时创建，SQLite由注册任务时初始化，不需要额外数据库服务。

```powershell
$env:MENDTRACE_HOME = Join-Path $PWD '.local\personal-state'
New-Item -ItemType Directory -Force .local | Out-Null
```

随后按 [02](02-MODEL-CONFIGURATION.md) 配置环境。不要把根 `.env.example` 直接当作有效凭据。受控run不会自动搜根目录.env；只用进程环境或显式 `--env-file`。在 L03 的独立 source 目录体验chat，不要在 MendTrace源码根让模型修改本项目。

## Docker 执行镜像

构建仅安装公开依赖，不调用模型；可能需要联网下载依赖，运行期容器无网络。

```powershell
.venv\Scripts\python.exe scripts/build_executor.py --result-file .local\hands-on-image.json
$image = (Get-Content .local\hands-on-image.json -Raw | ConvertFrom-Json).image_id
.venv\Scripts\python.exe -m mendtrace doctor --help
```

预期：构建成功，文件含 `sha256:` 开头不可变ID；输出文件必须未存在。重复构建改新文件名，勿覆盖旧记录。doctor的参数以help为准。构建不等于隔离测试通过；L04实际运行验证。此镜像是按动作启动的执行器，不是Web服务；无需docker compose或端口。

## 创建体验目录

```powershell
$python = (Resolve-Path .venv\Scripts\python.exe).Path
$lab = Join-Path $PWD ('.local\hands-on-' + [guid]::NewGuid().ToString('N').Substring(0,8))
$selection = & $python examples/hands-on/lab.py init --output $lab --image-id $image | ConvertFrom-Json
$task = $selection.task_id
$control = $selection.control
Push-Location "$lab/source"
& $python -m pytest tests -q
Pop-Location
```

预期：已知缺陷初始 **1 failed/1 passed**，退出1是有意保留的基线；不要先手工修复。初始化生成 source/tasks/profiles/facts.sqlite/每任务控制目录；不会改MendTrace业务文件。若路径已存在，生成器拒绝复用，换新目录。多文件版本加 `--multi`，基线应2 failed/1 passed。

## 更新与恢复

先保存私人验收表与证据。在项目根执行 `git status --short --branch`，有用户修改先处理；干净且develop时才 `git pull --ff-only origin develop`，再重新执行安装/pip check/help。不要reset/clean或覆盖未跟踪草稿。更新后创建新任务，旧冻结Profile不能随意换版本继续用。

恢复体验：重新运行上面的 `$lab = ...` 和 init 生成新目录。旧目录证据保留，MendTrace与用户仓库不受影响；无递归删除脚本。卸载或清理旧证据由你核对后另行操作。

[阅读入口](00-START-HERE.md) · [案例](04-HANDS-ON-LABS.md) · [记录表](05-ACCEPTANCE-CHECKLIST.md)
