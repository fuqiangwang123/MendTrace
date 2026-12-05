# 模型配置、安全与成本

先按[使用路线](usage.md)选择普通 chat 或受控 task。配置读取成功只说明字段有效，不代表网络连接、多轮工具调用或真实修复已验收。本次未调用真实模型。

## 首次准备：手动编辑文件

### 普通 chat

在你要操作的**可信目标项目根目录**手动创建 `.env`。例如目标目录为 `my-project`，文件就是 `my-project/.env`；MendTrace 的安装目录与目标目录可以不同。已有文件先备份并合并，不覆盖其他配置。

```dotenv
MENDTRACE_API_KEY=replace-with-your-api-key
MENDTRACE_PROVIDER=openai
MENDTRACE_BASE_URL=https://api.deepseek.com
MENDTRACE_MODEL=replace-with-an-available-model
MENDTRACE_THINKING_MODE=disabled
MENDTRACE_MAX_TOKENS=1024
```

Key 和模型名是占位内容，只在本机编辑器里替换。不能把真实 Key 发到聊天、写进命令参数或贴进截图。Base URL 示例采用 OpenAI 兼容协议；换服务时用自己的有效地址和模型，去掉不支持的 THINKING_MODE 扩展。项目只实现 disabled 扩展，不宣称支持需要持久化私有推理的工具协议。

| 字段 | 用途 |
|---|---|
| API_KEY | 服务认证，程序不会代购或充值 |
| PROVIDER | openai 为原生 SDK；litellm 需另装可选依赖 |
| BASE_URL | 服务入口，受控配置拒绝地址中的账户、密码、查询和片段 |
| MODEL | 供应商账户实际可用的模型名，没有自动认证承诺 |
| THINKING_MODE | 可选 disabled；不支持该扩展的服务应删除此行 |
| MAX_TOKENS | 普通 chat 单次输出上限，不是费用保证 |

**提交前，在目标项目根目录**检查忽略规则：

```powershell
git check-ignore -v .env
```

预期显示规则来源。无输出时，在该项目的本地 `.git/info/exclude` 手动添加 `/.env`，或者按项目规则更新 `.gitignore`，然后重查。MendTrace 的规则不会保护别的仓库。

再检查是否已经被跟踪：

```powershell
git ls-files -- .env
```

预期无输出。若已跟踪，忽略规则无效；停止提交和推送，先处理跟踪状态。已公开的真实 Key 需要撤销，删除文件不能替代撤销。

chat 从当前目录向父目录搜索 .env，进程变量优先于文件；同字段先 MENDTRACE_*，再 CORECODER_*，最后支持的提供商变量。不要在不可信目录启动。

### 受控 task

在 **MendTrace 源码根目录**的 `.local` 保存控制面配置。它必须位于本次目标源仓库和托管任务目录之外。如果目标恰好是 MendTrace 自身，改用另一个私有控制面目录。

先创建存放目录，不涉及 API：

```powershell
New-Item -ItemType Directory -Force .local
```

预期目录存在；权限失败时检查当前目录和访问权限，不改系统设置。用编辑器创建准确文件 `.local/model.env`，填写上面的字段；受控模式忽略 MAX_TOKENS，输出预算取 TaskSpec。

可按需补充：MENDTRACE_MAX_CONTEXT=32000（窗口）、MENDTRACE_OUTPUT_PARAMETER=max_tokens（或 max_completion_tokens）、MENDTRACE_FALLBACK_MODELS=（空值无后备模型，非空逗号分隔，最多四个）。值应符合所用模型限制，不把估计 Token 当账单。

在 **MendTrace 源码根目录**确认私有目录规则：

```powershell
git check-ignore -v .local/model.env
```

预期显示 .local/ 规则。再用 `git ls-files -- .local/model.env` 确认无输出；否则停止提交并处理。本仓库忽略 .env 和 .local/，其他仓库必须各自核实。

用已安装依赖的项目 Python 离线确认文件读取，不发请求：

```powershell
.venv\Scripts\python.exe -c "from pathlib import Path; from mendtrace.config import ControlledConfig; c=ControlledConfig.from_env(env_file=Path('.local/model.env').resolve(),environ={}); print({'key_present':bool(c.api_key),'sources':c.source_names,'provider':c.provider,'model':c.model})"
```

这条检查忽略进程变量以确认指定文件。预期 key_present 为 True、sources 含字段名；不会创建客户端。False 时检查内容、文件名和目录，异常时按脱敏错误检查字段。不要打印 c、c.api_key 或变量全集。实际任务仍须明确 --env-file 的绝对路径和 --model，前者不会自动满足 CLI 的显式模型门槛。

受控配置优先级：CLI 覆盖 > 进程 MENDTRACE_* > 显式文件 > 默认。不搜索目标 .env，不使用 CORECODER_* 或 OPENAI_API_KEY 兼容回退。准确字段见 [config.py](../mendtrace/config.py)，入口见 [run_cli.py](../mendtrace/tasks/run_cli.py)。

## 每次启动与每个任务

chat 进入可信目标项目后运行 mendtrace chat，会产生模型请求，可能收费。受控模式在冻结任务准备完成后用 task run --allow-api；它不是交互聊天，需求来自冻结的 TaskSpec。离线 --script 不发真实请求，不能与 env-file/model 混用。

每个任务记录 task-id、database、managed-root、profiles、verification-profile、approval-plan、报告目录和配置文件绝对路径，不记录 Key。重开终端从记录恢复，不依赖旧变量。终态或 unknown 写入不能盲目重放，参见[使用路线](usage.md)。

## 停用或清除

停止进程后，用编辑器清空 model.env 的 API_KEY，或保留非敏感字段并移走文件；chat 同样处理目标 .env。这不会撤销服务商凭据，也不会自动删除导出和备份。进程变量优先级更高时，关闭设置过变量的终端后重启。

环境变量仅作可选方式，不必用命令输入 Key。如先前设置过，可执行 `Remove-Item Env:MENDTRACE_API_KEY -ErrorAction SilentlyContinue` 清除当前进程变量；预期后续不再使用它，文件配置须单独停用。不修改系统环境。

## 预算与失败解释

受控可信默认上限：20 请求、20 轮、100000 总 Token、4096 单次输出、30 秒请求、300 秒任务；TaskSpec 只能降低。重试、摘要和 fallback 共享预算。CLI 无可信价格注入，不据 max_cost 声称金额保障。chat 默认 50 轮不等于受控预算和隔离。

401/403 查权限，404 查地址/模型，429 区分速率与额度，超时查网络。保存脱敏错误，不无限重试、不自动充值。缺失 usage 保留未知/估计语义，stopped 不是修复成功。

OpenAI SDK Chat Completions 和可选 LiteLLM 不等于所有供应商都已认证。外部连接、多轮工具表现和真实修复质量仍未完成用户体验。

[快速开始](quickstart.md) · [操作手册](usage.md)

## 完整配置参考

以下名称均带 `MENDTRACE_` 前缀，具体校验以 [config.py](../mendtrace/config.py) 为准。

| 后缀 | 默认值及范围 | 使用范围 |
|---|---|---|
| MODEL | gpt-5.5；实际服务可用名称 | chat / task |
| API_KEY | 空；仅本机配置 | chat / task |
| BASE_URL | 未指定；由适配器选择 | chat / task |
| PROVIDER | openai；或另装 litellm | chat / task |
| MAX_TOKENS | 4096 | 仅 chat 输出上限 |
| TEMPERATURE | 0 | 仅 chat |
| MAX_CONTEXT | 128000；受控为正整数且不超过 10^7 | chat / task |
| FALLBACK_MODELS | 空；逗号分隔，受控最多四个 | chat / task |
| THINKING_MODE | 未设置；仅支持显式 disabled | chat / task |
| OUTPUT_PARAMETER | max_tokens 或 max_completion_tokens | 仅受控 |
| HOME | 默认 ~/.mendtrace；启动进程前设置 | 产品状态 |

普通 chat 的提供商回退包含 OPENAI_API_KEY、DEEPSEEK_API_KEY 和 OPENAI_BASE_URL；受控配置不使用这些回退。MENDTRACE_HOME 不从 .env 初始化，不读取旧 CoreCoder 状态目录。MCP 位于状态目录的 mcp.json；Hooks 位于 hooks.json，来自显式可信宿主配置。

chat 适配器具有重试与 fallback；受控 SingleAttemptModel 关闭 SDK 隐式重试，预算客户端管理可追踪尝试。请求/任务超时、轮数、请求数、总 Token 和输出限额由 TaskSpec.budget_limits 给出，且只能降低控制面可信上限。CLI 没有可承诺精确金额保障的可信价格注入入口。未知计费值保持 null。
