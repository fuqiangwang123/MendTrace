# F006 上下文、模型预算与有界恢复

## 实施设计

保留原同步 Agent Loop、ContextManager 压缩算法与旧 chat。受控路径使用 BudgetedModelClient 包装每次实际单次尝试；真实适配器明确关闭 SDK 隐式重试，不借用旧 LLM.chat 的多层重试。默认离线，真实调用必须显式 allow_api 和有限 BudgetLimits；本轮验证不调用模型付费 API。

追加迁移保存 budget_usage/llm_attempts；每个尝试先预留输入估算与输出空间，摘要、重试、fallback 均经过同一入口。未知 usage/cost 保持 null 和原因；未知消耗保守占用估算额度，不记免费。请求、轮数、token、输出、单请求/任务时间均有限；有金额约束却缺可信价格时禁止发请求。估算不是供应商精确账单硬限，也不读取 Codex 订阅剩余额度。

TaskFactsProvider 每轮从 SQLite 重建固定 Commit、输入 hash、写范围、保护资产、当前动作和独立验证引用。ContextAssembler 计入完整 System、Schema、历史、附件和输出预留，先裁可选增强，再复用原压缩；必需事实放不下就停止，不削授权继续。摘要失败采用本地提取，不能绕预算额外总结或通过摘要改变事实。

模型单次失败按类型分类：认证和非法请求不重试；429 尊重有界 Retry-After/退避，连接和 5xx 有界重试；每次重试和 fallback 重新预留。流中断/EOF/取消不能把不完整工具参数执行成成功。Agent 的常规 chat 保持原兼容入口，受控预算配置按显式装配接入。

顺序沿唯一队列 F006.1 能力/limits → .2 记账 → .3 摘要入口 → .4 权威事实/裁剪 → .5 重试恢复 → .6 故障评测。F005 远端门禁已通过，开始按此设计实现；完整功能验收另记，不把局部通过当整体完成。

F006.1：BudgetLimits、ModelCapabilities 和单次 ModelClient Protocol 已实现。Frozen TaskSpec 预算只能降低可信 ceiling；拒绝 bool/非有限数/未知字段/输出预留超过总量。13 项局部测试与 Ruff 通过。其他 F006 子任务尚待实现，不声称已有完整预算治理。

F006.2：追加 v3 budget_usage/llm_attempts，不改 v1/v2 SQL。预留/开始/结算/未开始释放与事件共用事务；重启不重置配置、轮数或已用额度；未决尝试阻止新请求。缺 usage 保持 null 并保守占用预估输入+输出，缺可信价格时金额约束模式直接停止，已知零价与未知价格区分。实际 usage 超过估算时保存真实数值并阻止后续超量请求，不把估算冒充供应商硬账单。报告增加账本快照，不保存模型私密推理。开始时重新计算剩余任务超时，原冻结输入仍可降低显式可信限额。

F006.2局部/迁移/报告组合54 passed，Ruff通过。保留v1/v2实文件重开用例，追加v3；不是删除旧迁移验证。

F006.3：BudgetedModelClient/SummaryClient统一预留→开始→一次调用→结算，默认拒绝联网客户端，单独allow_api不能移除有限预算。SingleAttemptModel绕开旧chat循环，OpenAI with_options(max_retries=0)，LiteLLM显式关闭双方重试和fallback；有限流watchdog关闭所属stream，EOF/冲突身份/超量/取消均不重放。LLMResponse增加usage_known且旧数字UI保持兼容，受控历史去除reasoning_content。

102项模型/旧LLM/LiteLLM/压缩回归通过。实际本地HTTP 503服务器确认SDK只收到一次请求，未访问外部模型；LiteLLM为离线调用参数夹具，不冒充所有外部供应商网关行为。SDK当前使用httpx2，测试改用其公开DefaultHttpxClient复用现有依赖，无需安装另一套httpx；首次缺模块及统计文档滞后的失败记录保留。原assert不降低，更新实际源码统计后重测通过。

F006.4：TaskFactsProvider按每轮SQLite重建Commit/hash/允许写入/保护规则/登记Profile/近期动作和验证引用；可选增强只作不可信上下文。ContextAssembler计完整System/Schema/历史/输出预留，先裁可选，再复用原三层压缩；保留当前请求、工具配对及不可删事实，放不下明确停止。Agent复用原Loop并在预算停止时CAS记录stopped/原因，旧chat路径不变。

审查修复了“只压缩请求副本会在下轮反复总结”的问题：ContextAssembly返回已压缩历史，Agent写回原消息列表；保留摘要前缀配对，重复装配无需再次请求摘要。130项事实压缩/原状态机/模型入口/滚动摘要测试通过；包含原权限精确保持、三轮压缩、相同历史不重复摘要、必需上下文过长零请求、调用配对、预算耗尽落库和取消零调用。只比较真实夹具的规模与事实是否保持，不声称真实模型修复率。

F006.5：RetryPolicy对每请求总尝试/同模型重试/显式fallback、等待和抖动设界；认证/400停止，429尊重数字或HTTP日期Retry-After，过长等待直接停止而非提前重试。每次实际尝试有新预留和父尝试事件，摘要来源保留；已开始流的断裂不在备用模型重放。退避期间检查持久取消和任务剩余时间，审计/存储故障不重试网络。

ControlledConfig只读取显式可信env文件和指定MENDTRACE进程键，CLI式overrides优先、不插值、不扫描cwd父目录、不收集完整环境；API key不进入repr，带凭据/query的endpoint拒绝。58项重试/账本/单次入口/配置测试通过。专门审查补充“摘要401被旧压缩器降级吞掉后又请求主模型”的负向场景：认证/非法请求持久停预算，后续主请求零新增调用；数字配置错误不回显其私密原值。

F006.6：71项限额/单次入口/重试/配置/上下文/故障组合通过。真实本地SSE持续输出被有限deadline关闭，只收到一次SDK请求；结束审计失败保留running尝试，不网络重试，原请求错误类型与审计失败都保留为安全元数据。v2真实事件/工件字节及hash升级到v3不变；报告包含实际模型尝试、未知usage/cost仍null，私密推理不入报告。

离线F006-SYN-CONTEXT夹具记录：完整输入估算86830→425 token，8/8固定事实检查保持，2次脚本摘要与2条账本尝试一致，费用null。它不测真实模型修复率，不能仅凭token下降宣称任务能力提高。完整功能集中回归、打包和远端门禁另记。

## 学习背景、原理与数据流

旧内核的max_rounds仅限制外层Loop；摘要、创建流重试、SDK重试和fallback可能各自发请求。因此“每轮扣一次”不能限制实际调用。F006把最小预算单位放在一次provider尝试，保留旧chat兼容，受控任务才走新入口。

调用链是Agent.chat → ContextAssembler.build → TaskFactsProvider.snapshot → BudgetedModelClient.chat → BudgetManager.reserve/start → SingleAttemptModel.chat_once → BudgetManager.record。压缩使用同一客户端的summary_client，不创建不受约束的LLM。重试/fallback回到reserve，不能复用旧预留。

输入包括冻结TaskSpec预算、可信模型能力/价格、System/Schema/历史和可选增强；输出是LLMResponse及独立SQLite账本。模型结果不修改授权；动作仍由原Dispatcher检查，只有后续独立Verifier才可认定修复完成。

SQLite v3保存budget_usage的冻结配置/起始时间/逻辑轮数/停止原因，llm_attempts保存预留、实际开始、结果、usage和费用。事件与账本同事务。网络不放事务里；开始记录与真实请求之间仍有崩溃窗口，所以未决记录不能证明请求没有发送，也不能随意释放/重放。

已知usage用provider实际返回值结算，未知时保存null并保守占用估算输入+最大输出。输入token只是旧估算器的估计，实际返回可能更大：保存真实超量并阻止后续调用，而不改小结果使预算好看。价格未提供时费用unknown；显式可信零价与缺价格不同。金额约束缺价格直接拒绝。这不是查询ChatGPT Plus/Codex剩余额度的能力，也不是供应商精确账单硬限。

## 核心源码与Python知识

- BudgetLimits/ModelCapabilities为frozen dataclass，校验bool不充当int、非有限数、上下界和输出预留。frozen只限制属性重新赋值，不自动深度冻结嵌套容器；权威状态仍重新查询数据库。
- ModelClient是结构化Protocol：实现同名单次接口即可；offline夹具明确network_enabled=False，真实适配默认需要allow_api。开发测试不提供真实Key或访问付费端点。
- BudgetManager用短事务串行检查总量和未决尝试；reserve→start→record有各自明确状态，release只允许未开始。关闭进程或清空消息不会把账本归零。
- request_tokens把完整消息字段和Schema序列化后复用原估算器，另加framing和输出空间；不能只数可见对话正文。
- ContextAssembler先丢可选项，再复用ContextManager压缩，并以assistant/tool完整块裁剪。当前请求、固定事实和最后调用配对不可随意拆开。Agent写回压缩历史防止下轮重复付费摘要。
- SingleAttemptModel显式选择max_tokens或max_completion_tokens，不通过未计费的400适配循环猜参数；SDK创建有有限timeout，流阶段watchdog关闭所属stream。取消受SDK关闭和超时边界限制，不承诺瞬时杀线程或控制远端网关内部重试。
- RetryPolicy只按异常类型/status分类，不根据错误文本猜“500”；认证/非法请求停止，429等待有上限，过长Retry-After不提前重试。摘要认证失败即使被旧压缩器降级为本地提取，也不能再发主请求。

## 真实开发问题与取舍

先发现仅压缩请求副本会重复摘要，改为显式返回压缩历史写回Agent；再补三轮与重复装配测试。遇到SDK已经改用httpx2，选择公开DefaultHttpxClient适配实际安装版本，未盲目添加另一套HTTP依赖。源码统计随真实文件重算，原指标断言保留。

审计结束失败时不能把成功响应先交给Agent执行工具；必须保留未决意图并停止新请求。请求和审计同时失败时AttemptAuditError保留原异常类型，避免丢失主错误或把私密provider文本写入日志。

## 运行、断点与练习

```text
python -m pytest tests/unit/test_budget.py tests/unit/test_model_client.py tests/unit/test_model_retry.py tests/unit/test_controlled_config.py tests/integration/test_budget_context.py tests/integration/test_model_budget_faults.py -q
python -m pytest tests/integration/test_budget_context.py::test_offline_context_evaluation_records_size_and_fact_correctness -q -s
python scripts/verify.py --demo
```

在BudgetManager.reserve/start/record、ContextAssembler.build、Agent._full_messages、SingleAttemptModel.chat_once打断点，查看请求前的预留、真实usage/null、父尝试事件和每轮SQL事实。单测中的本地HTTP/SSE不是外部模型API。低请求额度的真实TaskStore/Dispatcher脚本夹具可观察task.state=stopped、stop_reason=request_limit和导出的尝试，原始源码/测试不改。

## 面试问答

1. 为什么max_rounds不够？摘要和多层重试不一定对应新Loop轮次，必须在实际尝试边界记账。
2. 为什么unknown不能填0？失败/断流可能已经收费，0代表已知没有消耗；混写会放大请求和误导评测。
3. 摘要如何不扩大权限？只压缩对话，固定Commit、写范围和保护事实每轮从SQLite重建，工具仍走策略分发。
4. 为什么先裁可选增强？RepoMap/Skill/Memory不能挤掉授权和验证事实；能本地裁剪时不必先花请求摘要。
5. 为什么关闭两层retry？SDK和外层同时重试会乘法放大，账本只见一次函数调用无法解释真实请求。
6. token估算是否为费用硬限？不是；必须区分输入估算、provider usage、可信价格和未知账单，并报告实际超量。

## 集中验收（2026-12-02）

scripts/verify.py --demo：1068 passed、2 skipped（Windows POSIX mode/resource）、1 deselected（付费live），345.72秒。Ruff/compileall/pip check/工程门禁/离线Demo均通过；sdist/wheel、Twine、分发隐私排除、独立安装69源码一致和43通过1跳过资源回归通过。所有真实SDK验证均为本地HTTP/SSE，不调用外部付费模型；原HTTP夹具stderr及anyio告警保留。

本功能为控制面预算/上下文，不依赖尚未实现的F007容器后端来通过自身逻辑验收，避免反向循环依赖；F007/F008和F003恢复的真实Docker门禁继续独立执行，不降低标准。专门自审/测试质量/安全检查已完成，新提交历史敏感扫描通过；远端CI待验，尚不标完整功能COMPLETED。

## 预先核对的接口与测试计划

既有 LLM.chat 同时包含创建流重试、400 参数适配、流中断重试和模型 fallback，因此不能在它外面简单包一层次数计数。新的单次入口必须绕开这些循环，并在 finally 关闭实际 stream；旧 chat 的断流、reasoning passthrough、LiteLLM 回归保留。

既有 LLMResponse 的数字 0 默认值继续兼容旧 UI，但新增 usage_known 后受控账本只把实际收到且类型有效的 usage 视为已知。缺失、空/null、失败流不把 0 写成已测账单；私密推理不进入受控历史或事件。

离线验收计划包含：摘要与主请求共享次数、失败请求和 fallback 分别计数、重启保留预算、未知 usage/价格、取消优先、429 Retry-After、认证/400 不重试、SDK 单次请求与 finally close、超长 System/Schema/必需事实停止、多轮压缩事实保真、工具调用配对及原 chat 兼容。真实模型修复率不在离线结果中声称。

2026-12-02核对 [LiteLLM 官方 routing 文档](https://docs.litellm.ai/docs/routing)：num_retries 与 provider SDK 的 max_retries 是不同层级。受控适配不能只关闭其中一层，也不能默认继承 Router 或服务端的自动 fallback；不支持可核验单次语义的配置须明确拒绝，不能假装完整计数。资料核对没有发起模型 API 请求。

远端验收：源提交`cc397f2953f830860261a8a3525697f2924c2ad8`，[CI 46808278597](https://github.com/fuqiangwang123/MendTrace/actions/runs/46808278597)全15项通过（Linux/macOS/Windows × Python 3.10—3.13、lint、打包与工程门禁）。真实远端develop SHA已核对；main未合并。
