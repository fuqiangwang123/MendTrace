# 模型与状态配置参考

先选操作方式。普通对话从可信项目目录启动，使用模型服务和宿主工具。受控修复读取显式控制面配置，并在独立 Docker 环境中执行和验证候选。脚本练习可跳过模型配置。[逐步操作](usage.md)

## 普通对话配置

在目标项目中准备一个被 Git 忽略的 `.env`，填入实际服务的 Key 和模型 ID。原生适配器使用 OpenAI SDK 与兼容的 Chat Completions 接口。下面以 OpenAI 地址为例。

```dotenv
MENDTRACE_API_KEY=replace-with-your-api-key
MENDTRACE_MODEL=replace-with-an-available-model
MENDTRACE_BASE_URL=https://api.openai.com/v1
MENDTRACE_PROVIDER=openai
MENDTRACE_MAX_TOKENS=1024
```

对话先加载当前或父目录的 `.env`，已设置的同名进程变量优先。按字段查 `MENDTRACE_*`、旧版兼容 `CORECODER_*`，再查支持的供应商变量。CLI 的模型、URL 和 Key 参数可覆盖配置。用 `--resume` 恢复时也会优先沿用会话模型，显式 `--model` 可覆盖。建议将真实 Key 保存在本机文件或环境，避免进入命令历史。

切换到兼容服务时换用实际 URL 和模型 ID。例如使用 DeepSeek 兼容地址的非思考模式时，可显式设置 `MENDTRACE_THINKING_MODE=disabled`。换用不支持该字段的服务时去掉它。当前配置只支持显式 `disabled`。模型须支持所用的 API 与工具调用形态。

若选择 `MENDTRACE_PROVIDER=litellm`，先在已激活的虚拟环境、MendTrace 源码根目录执行 `python -m pip install -e ".[dev,litellm]"`。`litellm` 是可选依赖，实际模型 ID 与连接参数以服务方和适配器为准。

## 受控修复配置

脚本模式用 `task run --script 路径`，使用预先保存的模型响应。真实服务模式用 `task run --allow-api`。模型须由 `--model` 或进程环境中的 `MENDTRACE_MODEL` 显式选择。配置可经进程环境传入，或用 `--env-file` 加载可信的 `model.env`，该文件应在目标仓库和任务工作区之外。

```dotenv
MENDTRACE_API_KEY=replace-with-your-api-key
MENDTRACE_MODEL=replace-with-an-available-model
MENDTRACE_BASE_URL=https://api.openai.com/v1
MENDTRACE_PROVIDER=openai
MENDTRACE_MAX_CONTEXT=32000
MENDTRACE_OUTPUT_PARAMETER=max_tokens
```

模型选择门槛会在读取环境文件前检查。仅在 `model.env` 中设置 `MENDTRACE_MODEL` 时，启动命令仍需显式指定 `--model`，或者在当前进程设置该变量。受控配置按 CLI 覆盖、进程 `MENDTRACE_*`、显式文件、默认值的顺序取值。模型配置不从目标仓库搜索。启动时只使用一种模型模式。`--script` 与 `--model`、`--env-file` 不能同时传入。

在**已激活环境**中可离线检查文件能否解析，并仅查看 Key 是否已配置：

```powershell
$modelFile = '替换为可信 model.env 的绝对路径'
python -c "from pathlib import Path; import sys; from mendtrace.config import ControlledConfig; c = ControlledConfig.from_env(env_file=Path(sys.argv[1]).resolve(), environ={}); print({'key_present': bool(c.api_key), 'sources': c.source_names, 'provider': c.provider, 'model': c.model})" $modelFile
```

`environ={}` 让这次检查只看指定文件和默认值。`key_present: True` 表示已读取到非空值，字段解析和账号可用性分别检查。真实任务入口和前置输入见[受控任务手册](usage.md#6-准备和管理受控任务)。

## 环境变量

下列字段统一以 `MENDTRACE_` 为前缀。

| 后缀 | 默认值或要求 | 作用 |
| --- | --- | --- |
| `MODEL` | `gpt-5.5` | 指定模型。使用账号实际支持的 ID。真实受控任务仍须显式指定。 |
| `API_KEY` | 空 | 模型服务凭据。普通对话还支持 `OPENAI_API_KEY`、`DEEPSEEK_API_KEY`。 |
| `BASE_URL` | 由适配器选择 | 模型入口，普通对话可从 `OPENAI_BASE_URL` 回退。受控地址不能带账号密码、查询参数或片段。 |
| `PROVIDER` | `openai` | 适配器，也可用可选的 `litellm`。 |
| `MAX_TOKENS` | `4096` | 普通对话的单次输出上限。受控输出限额来自 `TaskSpec.budget_limits`。 |
| `TEMPERATURE` | `0` | 普通对话的采样温度。 |
| `MAX_CONTEXT` | `128000` | 上下文窗口估值。受控配置要求正整数，最大 `10000000`。 |
| `FALLBACK_MODELS` | 空 | 逗号分隔的候选模型，受控任务最多四个。 |
| `THINKING_MODE` | 未设置 | 仅支持显式 `disabled`。 |
| `OUTPUT_PARAMETER` | `max_tokens` | 受控输出字段名，可改为 `max_completion_tokens`。 |
| `HOME` | `~/.mendtrace` | 在程序启动前设置 `MENDTRACE_HOME` 可指定产品状态目录。 |

状态目录用于会话、检查点和运行配置。MCP 读取其中的 `mcp.json`，Hooks 读取 `hooks.json`。若改变状态目录，恢复会话时也要使用相同的值。

## 预算与诊断

受控任务预算来自 `TaskSpec.budget_limits`，可以降低控制面设定的上限。默认上限为 20 请求、20 轮、100000 总 Token、4096 单次输出、30 秒请求和 300 秒任务。重试、摘要及备用模型共享预算。未知 Token 或成本可在报告中显示为 `null`。供应商实际计费以服务记录为准。

| 现象 | 先核对 |
| --- | --- |
| `No API key found` | 运行目录、文件名和字段名，或者当前进程是否有对应环境变量。 |
| HTTP 401/403 | 凭据、模型权限、项目与服务地址是否匹配。 |
| HTTP 404 | 服务路径和模型 ID。 |
| HTTP 429 | 速率上限和账号额度。 |
| 受控模式提示缺少显式模型 | 启动命令给出 `--model`，或在进程设置 `MENDTRACE_MODEL`。 |
| 受控模式拒绝配置路径 | 文件放到模型控制目录，并确认它在目标和候选工作区之外。 |
