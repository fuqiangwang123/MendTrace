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

## 预先核对的接口与测试计划

既有 LLM.chat 同时包含创建流重试、400 参数适配、流中断重试和模型 fallback，因此不能在它外面简单包一层次数计数。新的单次入口必须绕开这些循环，并在 finally 关闭实际 stream；旧 chat 的断流、reasoning passthrough、LiteLLM 回归保留。

既有 LLMResponse 的数字 0 默认值继续兼容旧 UI，但新增 usage_known 后受控账本只把实际收到且类型有效的 usage 视为已知。缺失、空/null、失败流不把 0 写成已测账单；私密推理不进入受控历史或事件。

离线验收计划包含：摘要与主请求共享次数、失败请求和 fallback 分别计数、重启保留预算、未知 usage/价格、取消优先、429 Retry-After、认证/400 不重试、SDK 单次请求与 finally close、超长 System/Schema/必需事实停止、多轮压缩事实保真、工具调用配对及原 chat 兼容。真实模型修复率不在离线结果中声称。

2026-12-02核对 [LiteLLM 官方 routing 文档](https://docs.litellm.ai/docs/routing)：num_retries 与 provider SDK 的 max_retries 是不同层级。受控适配不能只关闭其中一层，也不能默认继承 Router 或服务端的自动 fallback；不支持可核验单次语义的配置须明确拒绝，不能假装完整计数。资料核对没有发起模型 API 请求。
