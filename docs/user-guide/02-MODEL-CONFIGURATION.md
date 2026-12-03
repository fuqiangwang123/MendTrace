# 模型配置、安全与成本

## 实现能力与验证边界

`LLM` 使用 OpenAI SDK 的 Chat Completions 流式接口，支持工具Schema、tool_calls和usage；`SingleAttemptModel` 为受控模式关闭SDK隐式重试并约束流结束、超时与输出。`LiteLLM` 为可选适配，需要安装 `.[litellm]`，本轮未逐一认证其中供应商。原生接口不使用Responses或Anthropic Messages。兼容协议不等于所有供应商参数和模型都已实测。

DeepSeek具备代码接入条件。2026-12-03查阅[官方入门](https://api-docs.deepseek.com/quick_start/agent_integrations/)：OpenAI格式Base URL为 `https://api.deepseek.com`，当前列出的模型包含 `deepseek-flash` 和 `deepseek-v4-pro`。名称和可用权限以你体验当天控制台为准，不照搬已退役的历史名称。本轮未请求模型，连接、流式usage、多轮工具调用与实际修复效果待你验收。

## 推荐：当前PowerShell进程配置

以下只在你决定开始真实体验后执行；读密钥时不回显，也不放命令参数和历史中。

```powershell
$secret = Read-Host '输入你的 API Key（不回显）' -AsSecureString
$env:MENDTRACE_API_KEY = [System.Net.NetworkCredential]::new('', $secret).Password
Remove-Variable secret
$env:MENDTRACE_PROVIDER = 'openai'
$env:MENDTRACE_THINKING_MODE = 'disabled'
$env:MENDTRACE_BASE_URL = 'https://api.deepseek.com'
$env:MENDTRACE_MODEL = 'deepseek-flash'
$env:MENDTRACE_MAX_CONTEXT = '32000'
$env:MENDTRACE_OUTPUT_PARAMETER = 'max_tokens'
$env:MENDTRACE_FALLBACK_MODELS = ''
$env:MENDTRACE_MAX_TOKENS = '1024'
```

不要 `echo` Key、打印Config对象、Get-ChildItem Env: 或贴整个环境。环境仅本进程有效。结束后 `Remove-Item Env:MENDTRACE_API_KEY`，关终端并不删除已保存的.env。

替代：手动编辑 `.local\model.env`（不在source/tasks内），只写 MENDTRACE_API_KEY/MODEL/BASE_URL/PROVIDER/MAX_CONTEXT/OUTPUT_PARAMETER/FALLBACK_MODELS/THINKING_MODE，然后受控run加 `--env-file (Resolve-Path .local\model.env)`。当前run在读env-file前检查显式模型，务必同时 `--model $env:MENDTRACE_MODEL` 或写明实际模型名。优先级：CLI覆盖 > 进程MENDTRACE_* > 显式文件 > 默认。不向目标/父目录搜索配置。chat另有兼容CORECODER_*和提供商通用变量，并自动寻找.env，勿在不可信目录使用。

离线确认读取（不会建立客户端）：

```powershell
& $python -c "from mendtrace.config import ControlledConfig; c=ControlledConfig.from_env(); print({'key_present':bool(c.api_key),'sources':c.source_names,'provider':c.provider,'model':c.model,'context':c.max_context_tokens})"
```

只输出存在性及非敏感字段。不要输出Base URL全文（自定义服务路径可能私有）。切换供应商时改PROVIDER/BASE_URL/KEY/MODEL，重新运行；冻结任务的预算/模型恢复条件仍须满足。SDK openai后端可接兼容服务，不需因DeepSeek另写适配器。

## 两个真实入口（仅供你亲自运行）

基础交互在 L03 的独立可信source目录：`& $python -m mendtrace chat`。输入 `/help` 看交互命令；`/exit`退出。工具审批勿用 `--yes` 全开。chat没有CLI max-rounds硬预算参数：内部Agent默认50轮，输出取MAX_TOKENS；不能把受控预算承诺套到chat。先用单次无工具Prompt，再做受控任务。

受控完整任务使用 L05 的 `task run --allow-api`；自然语言任务来自初始化时冻结的 TaskSpec.issue_snapshot，**不是交互REPL**。任务之后不能直接改JSON并称同一冻结任务；需要新建task。工具调用明细主要在持久事件/报告，不保证终端逐条流式展示。

## 预算字段与实际含义

| TaskSpec.budget_limits | 本体验值 | 含义 |
|---|---:|---|
| max_requests | 8 | 推理、摘要、重试、fallback共享次数 |
| max_rounds | 8 | Agent执行轮数，不等于工具总数 |
| max_total_tokens | 60000 | 事前估算/预留、事后usage；非精确账单 |
| max_output_tokens | 1024 | 每请求输出预留，含供应商计入的输出 |
| request_timeout | 30 | 单次秒数 |
| task_timeout | 300 | 整任务秒数 |

可信默认上限在 runtime/budget.py：20请求、20轮、100000总Token、4096输出、30秒请求、300秒任务。TaskSpec只能降低，不能任意放大。`--max-candidates`默认3，可设1缩小候选次数，但不能替代请求预算。总费用max_cost虽有代码字段，CLI未配置可信价格注入，设置后可能因 trusted_price_missing 停止；不要编造金额保障。内置chat价格也不是当前账单依据，本指南不估固定总费用。

优先L03单次问答、L05单文件再L12多文件；多轮、摘要、模型失败重试更费请求。只扫描这个小仓库，RepoMap给256 tokens，不反复粘大仓库。usage、尝试次数和耗时见run结果budget/duration_ms及llm_attempts，未知不能写0。达到上限正常stopped不代表修复成功。

Ctrl+C是手动终止；另终端可 `task cancel` 记录取消标记。不强杀未知进程、不自动重放unknown写操作。401/403查Key权限，404查Base URL和模型，429区分速率与余额，超时检查网络/代理/服务并保存脱敏错误；预算仍限制重试。余额不足先停止，由你在供应商账户确认，不自动充值。错误分类见 models/retry.py。

`.gitignore`忽略.local与.env不代表其他新文件自动安全；提交前用 `git status`、`git diff --cached`检查，不把凭据放Prompt、Skills、Memory、日志或截图。
[阅读入口](00-START-HERE.md) · [案例](04-HANDS-ON-LABS.md) · [记录表](05-ACCEPTANCE-CHECKLIST.md)

可复制的[配置示例](../../examples/hands-on/model-config.example.txt)仅含占位Key；复制到.local后手动填写，勿在聊天中粘贴凭据。

## DeepSeek 当前思考模式的协议限制与修正

2026-12-03再次核对[官方Thinking Mode协议](https://api-docs.deepseek.com/guides/thinking_mode/)：携带tools的思考模式要求后续回传reasoning_content。受控模式有意不把私有推理持久化，因此本轮增加显式 `MENDTRACE_THINKING_MODE=disabled`，将 `extra_body.thinking.type=disabled` 传入chat/受控单次适配器。默认不发送该供应商扩展，普通OpenAI兼容服务保持原行为；当前只接受disabled，不能配置enabled并声称完整支持思考模式工具链。

使用上面的DeepSeek配置务必保留此行；换到不支持thinking扩展的服务时 `Remove-Item Env:MENDTRACE_THINKING_MODE -ErrorAction SilentlyContinue`。这是离线Mock验证的参数与接线修复，没有真实请求证明；实际DeepSeek连接和多轮工具调用仍待你验收。输出预算太小导致incomplete_model_response时先保存证据，不无限提高Token或自动重试。
