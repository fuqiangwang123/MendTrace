# MendTrace 参考功能与源码矩阵（阶段七）

日期：2026-11-29。设计已确认，尚未复用实现或运行参考项目。下方原矩阵和固定链接完整保留。阶段七以F001—F012为开发编号；原OH/MINI/TRAE等为来源机制编号。

## 阶段七参考取舍与迁移约束

| 功能 | 具体固定源码/关键符号（链接定义见下方原矩阵） | 机制/与当前差异 | 建议借鉴 | 不照搬 |
| --- | --- | --- | --- | --- |
| F001 | [Trae base][trae-tools] ToolExecResult/ToolResult/ToolExecutor.execute_tool_call | 原Tool文本结果→结构化执行/结果 | 状态、错误、分发责任 | 完整async体系 |
| F002 | [OH Worktree][oh-worktree] WorktreeManager.create_worktree；[aider GitRepo][aider-git] | 原cwd/局部diff→固定基线/仓库管理 | 生命周期、dirty/diff | -B强制重置、自动commit、共享venv、force删除 |
| F003 | [OH tasks][oh-tasks] BackgroundTaskManager；[Session Memory][oh-session-memory] build_session_memory_document | 参考内存任务/连续性；本项目增加SQLite动作真源 | 资源归属、目标/下一步/证据 | 内存字典冒充持久恢复、argv传凭据 |
| F004 | [OH checker][oh-permissions] PermissionChecker.evaluate | 原工具名审批→参数/路径/作用域 | 显式决策、路径规则 | 弱化Plan的允许优先；信任未知Hook/MCP |
| F005 | [OH events][oh-events] ToolExecutionStarted/Completed；[Trae轨迹][trae-trajectory] TrajectoryRecorder | 原回调→持久关联证据 | 事件类型、调用关联 | 全量无界日志、reasoning默认全文落盘 |
| F006 | [mini agent][mini-agent] DefaultAgent.query/step；[OH compact][oh-compact]；[CostTracker][oh-cost] | 原压缩/usage→统一请求预算/权威事实 | 限制、估算、连续性 | 将下轮检查称账单硬限、双重Runtime |
| F007 | [OH Docker][oh-docker] DockerSandboxSession._build_run_argv/start/exec_command/stop | 原宿主子进程→受限执行面 | 禁网、限额、生命周期 | 多后端/终端平台；声称域名策略已生效 |
| F008 | [mini协议][mini-protocol] Model/Environment；[Trae评测][trae-eval] BenchmarkEvaluation | 原读改测→独立业务裁判 | 控制/执行、候选/验证分离 | submission即成功、沿用污染候选目录 |
| F009 | [mini SWE runner][mini-swebench] process_instance/update_preds_file；[Trae评测][trae-eval] | 软件测试→逐任务领域评测 | 冻结输入、逐实例结果 | 直接下载全部SWE或复用作者效果数字 |
| F010 | [loader][oh-loader] load_skill_registry；[frontmatter][oh-frontmatter] parse_skill_metadata；[SkillTool][oh-skill-tool] execute | 原无原生链→显式SKILL.md | 来源/元数据/按需正文 | 插件市场、不透明自动执行；将渐进披露说成完全懒I/O |
| F011 | [aider Map][aider-map] RepoMap.get_repo_map/get_ranked_tags/get_tags | 原grep→结构/预算/缓存 | 地图思路、失效 | tree-sitter/PageRank/多语言直接照搬；称精确调用图 |
| F012 | [manager][oh-memory-manager] add/remove；[schema][oh-memory-schema] is_memory_expired；[search][oh-memory-search] find_relevant_memories | 原Session→独立治理知识 | 元数据/TTL/关键词 | 目录hash分裂、自动永久写入、文件/DB双真源 |

OpenHarness `6007fcc371541e3d37fc617965378b532e194698`、mini `04d809ceab9df28f9adaed044884180159172930`、Trae `e839e559ac61bdd0e057c375dd1dee391fee797d` 均MIT；aider `5dc9490bb35f9729ef2c95d00a19ccd30c26339c` 为Apache-2.0。原主体CoreCoder `8844c683af626ceef03ad31e6d34a9c234fc540b` 为MIT。具体LICENSE固定链接和仓库地址在下方原矩阵。

来源精确定位：[37文件索引](reference_source_index.json)含path/固定URL/Blob SHA/定义行；18机制分析（历史本地证据未公开）。未重新下载全部项目，未把静态阅读记成参考运行。新增规格必须沿用固定SHA，版本变更单独审阅。

代码复用：保留原LICENSE/版权，UPSTREAM和THIRD_PARTY_NOTICES记录来源/Commit/修改范围。aider第一版仅借鉴设计独立实现，不复制Apache代码；未来若复制须保留适用许可证/NOTICE/修改声明，不能统一称原创MIT。依赖/基础镜像/任务数据也核验许可。未来是否复制代码不改变本阶段“未实现”的状态。

官方机制辅助文档（2026-11-29核对）：[Docker资源](https://docs.docker.com/engine/containers/resource_constraints/)、[挂载](https://docs.docker.com/engine/storage/bind-mounts/)、[jsonschema校验](https://python-jsonschema.readthedocs.io/en/stable/validate/)、[PyYAML](https://pyyaml.org/wiki/PyYAMLDocumentation)。这些支持技术用法，不证明本机运行能力；实际安装版本后续锁定。

## 附录：既有源码矩阵与完整固定链接（保留）

# CoreCoder 参考功能与源码矩阵

日期：2026-11-28（Asia/Shanghai）。配套报告：总体完善方案（历史原件仅本地归档）。本矩阵整理已经完成的源码调查，不表示参考项目在本机运行通过。拟议能力尚未开发；推荐等级不是开发顺序。

## 1. 版本及证据口径

| 代号 | 仓库 | 固定 Commit | 证据 |
| --- | --- | --- | --- |
| C | [he-yufeng/CoreCoder](https://github.com/he-yufeng/CoreCoder) | `8844c683af626ceef03ad31e6d34a9c234fc540b` | 本地源码＋复现报告（历史原件仅本地归档） |
| OH | [HKUDS/OpenHarness](https://github.com/HKUDS/OpenHarness) | `6007fcc371541e3d37fc617965378b532e194698` | 关键源码静态复核，未本机运行 |
| MINI | [SWE-agent/mini-swe-agent](https://github.com/SWE-agent/mini-swe-agent) | `04d809ceab9df28f9adaed044884180159172930` | 关键源码静态复核，未本机运行 |
| TRAE | [bytedance/trae-agent](https://github.com/bytedance/trae-agent) | `e839e559ac61bdd0e057c375dd1dee391fee797d` | 关键源码静态复核，未本机运行 |
| AIDER | [Aider-AI/aider](https://github.com/Aider-AI/aider) | `5dc9490bb35f9729ef2c95d00a19ccd30c26339c` | 关键源码静态复核，未本机运行 |
| BOOK | [optimalone/build-your-own-coding-agent](https://github.com/optimalone/build-your-own-coding-agent) | `5ad39f96619b2c3836d630e3e78b050cd4a0ee04` | 附录源码＋历史审查，未本机运行 |

“实现”指找到对应源码；“运行验证”必须有运行证据。完整度与验证程度分列，不把静态存在写成本机成功，不把参考功能写成 CoreCoder 已有功能。所有轻量迁移建议均为设计推断，不是已完成改造。

## 2. CoreCoder 原有能力去重

| ID | 能力与源码 | 当前实现／验证 | 允许讨论的增量 |
| --- | --- | --- | --- |
| C01 | Loop／ReAct：[Agent.chat][c-agent] | 模型—工具—观察循环，轮数上限；离线＋真实只读通过 | 任务控制、停止语义；不能重复新增 Loop |
| C02 | Function Calling：[LLM.chat、_drain][c-llm] | Schema、流式调用组装；真实 read_file 通过 | 参数约束、可追踪错误，不能包装为首次工具调用 |
| C03 | Registry：[ALL_TOOLS][c-tools]、[Tool.schema][c-base] | 实例列表和名称映射；软件测试通过 | 能力声明、值域验证、资源关闭 |
| C04 | Planning／Plan Mode：[Agent._permit][c-agent]、[TodoWriteTool][c-todo] | 清单和只读模式；离线通过；无持久任务计划 | 结构化任务／审批状态，不重写基础 Plan 开关 |
| C05 | MCP：[MCPClient、load_mcp_tools][c-mcp]、[HTTP transport][c-mcp-http] | stdio／HTTP、工具／资源／提示、取消重连；本机 fixture 通过 | 业务接入、统一策略、协议评测；公网服务待验 |
| C06 | Session：[save_session、read_session、fork_session][c-session] | 保存、恢复、列表、fork、比较、导出；离线通过 | 与持久任务关联；不能称已有副作用恢复 |
| C07 | Memory／Context：[ContextManager][c-context] | 消息、摘要、Todo 和提示重注入；无独立长期记忆 | 有来源和失效的受控知识、统一上下文预算 |
| C08 | Compaction：[maybe_compress、_safe_split][c-context] | 三层压缩和工具消息配对；离线通过，真实质量未验 | 事实保留、完整预算、故障恢复和保真评测 |
| C09 | Hooks：[Hooks.run_pre、run_post、_fire][c-hooks] | Pre/Post、exit 2、超时；离线通过，Pre 早于审批 | 信任、执行边界、失败策略；不包装基础 Hooks |
| C10 | Checkpoints：[record、wrote、undo][c-checkpoints] | 文件字节持久撤销和变更检查；离线通过 | 任务归属与工件回退；不承诺全部副作用回滚 |
| C11 | 权限：[Permission.check][c-permissions] | 工具级批准／拒绝／记住；无完整路径边界 | 操作参数、路径、资源及授权有效范围 |
| C12 | 子 Agent：[AgentTool._new_subagent、execute、_dependency_waves][c-subagent] | 独立消息／Todo、共享模型／权限／Hooks、依赖波次；离线通过 | 角色能力、写入归属、取消与配额；基础多角色不是新增 |
| C13 | 并行：[Agent._exec_tools_parallel][c-agent]、[FILE_MUTATION_LOCK][c-base] | 线程池、结果排序、写锁；离线通过 | 冲突与资源调度，不把基础并发作为新增 |
| C14 | 流式／Token／重试：[LLM][c-llm] | 文本／reasoning、usage、价格、重试／fallback；普通真实流通过 | 共享预算、未知价格、失败请求记账；新模型价格为 null |
| C15 | 文件与 Shell：[工具目录][c-tools]、[BashTool][c-bash] | read/write/edit/glob/grep/bash；离线通过；真实模型仅读 | 符号／Repo Map、统一后端、可信测试；黑名单不是沙箱 |
| C16 | 自动测试：[tests][c-tests] | 508 通过、2 跳过；无独立修复效果评测 | 冻结任务、独立验证、故障注入和消融 |
| C17 | Skills／Worktree／Docker／持久任务 | 固定运行包未见完整原生链路；依据 [原始审查][c-review] 及本地源码 | 可作为新增方向；尚未实施，不能计入当前能力 |

## 3. OpenHarness 重点矩阵

Loop 影响列：外部表示可置于装配／控制层；边界表示需改工具入口或添加生命周期检查；大改表示若原样复制会显著改变当前架构。此为迁移判断，不是已验证兼容性。

| ID／参考功能 | 实际源码与关键函数 | 实现及工程问题 | CoreCoder 对照／建议 | Loop、依赖与复杂度／岗位价值 |
| --- | --- | --- | --- | --- |
| OH01 Skills 发现 | [loader.py][oh-loader]：`load_skill_registry`、`load_skills_from_dirs` | bundled、用户、项目、插件来源，发现 SKILL.md | C 无；强烈推荐精简用户／项目两级 | 外部；路径扫描和来源管理，中；扩展与配置工程 |
| OH02 项目／用户管理 | [loader.py][oh-loader]：`get_user_skill_dirs`、`discover_project_skill_dirs` | 兼容目录、Git root 范围、由宽到窄；项目加载开关 | 借鉴来源与开关，不静默信任项目规程 | 外部；覆盖冲突、链接和信任，中；权限与工程配置 |
| OH03 元数据 | [_frontmatter.py][oh-frontmatter]：`parse_skill_metadata`；[types.py][oh-skill-types]：`SkillDefinition` | YAML safe_load、描述、模型／用户调用限制及路径 | 推荐少字段、大小与类型约束 | 外部；可选 PyYAML，小到中；协议与输入校验 |
| OH04 注册 | [registry.py][oh-registry]：`register`、`get`、`list_skills` | 名称／别名索引，后项覆盖相同键 | 借鉴 Registry，显式提示冲突和来源 | 外部；轻量字典，中；可维护扩展契约 |
| OH05 按需披露 | [skill_tool.py][oh-skill-tool]：`SkillTool.execute` | 按名返回正文，禁止模型调用的 Skill 被拒绝 | 新增 load_skill 工具；正文按需进入提示，不宣称磁盘 I/O 全惰性 | 工具边界；来源及内容预算，中；上下文工程 |
| OH06 Durable Memory | [manager.py][oh-memory-manager]：`add_memory_entry`、`remove_memory_entry` | Markdown、索引、签名去重、文件锁、原子写 | C 仅摘要／Session；推荐有确认边界的轻量记忆 | 外部／上下文；SQLite 或文件，小到中；数据与持久化 |
| OH07 来源／scope／TTL | [schema.py][oh-memory-schema]：`is_memory_expired`、签名与元数据函数 | 类型、private/project/team、source、时间、TTL、disabled、supersedes | 推荐来源／失效／仓库归属；scope 字段不是身份 ACL | 外部；冲突、失效与隐私，中；数据治理 |
| OH08 过期扫描 | [scan.py][oh-memory-scan]：`scan_memory_files` | 默认排除禁用、过期记录，读取容错 | 推荐过滤；不称自动纠错或删除 | 外部；失效规则和索引一致性，中；可靠性 |
| OH09 记忆检索 | [search.py][oh-memory-search]：`find_relevant_memories` | 关键词、元数据加权、重要性、使用量和时间 | 轻量检索值得借鉴；非向量检索，中文字符匹配有噪声 | 外部；无必需向量服务，中；检索与评测 |
| OH10 项目记忆路径 | [paths.py][oh-memory-paths]：`get_project_memory_dir` | 当前绝对目录哈希持久目录 | 不照搬为仓库身份，避免同仓库多 Worktree 分裂 | 外部；稳定仓库 ID／版本，中；数据归属 |
| OH11 Session Memory | [session_memory][oh-session-memory]：`update_session_memory_file`、`build_session_memory_document` | 目标、下一步、已验证工作、工件、近期消息；长度限制 | 推荐结构化事实＋连续性文档；不替代任务状态 | 上下文边界；持久状态关联，中；长任务与恢复 |
| OH12 自动提取 | [query_engine.py][oh-query-engine]：`_extract_durable_memories` | 可选提取并记录写入路径／错误 | 先受控确认，不自动保存所有模型判断 | 外部；额外模型调用、污染，中；质量治理 |
| OH13 Worktree | [worktree.py][oh-worktree]：`WorktreeManager.create_worktree`、`remove_worktree`、`cleanup_stale` | 校验 slug、创建／复用／列出／回收，链接大目录 | 强烈推荐任务工作区；不照搬共享 .venv、分支重置、强制清理 | 外部；Git，dirty 与补丁保护，中；隔离与并发 |
| OH14 Docker | [docker_backend.py][oh-docker]：`DockerSandboxSession._build_run_argv`、`start`、`exec_command`、`stop` | 长驻容器、挂载、CPU／内存限制、固定无网络 | 推荐受限后端；域名规则未在 Docker 执行；不假设配置即安全 | 工具边界；Docker／镜像，中高；资源与执行安全 |
| OH15 srt／路径 | [adapter.py][oh-adapter]：`get_sandbox_availability`、`wrap_command_for_sandbox`；[path_validator.py][oh-path] | srt 可用性和配置包装、路径相关约束；原生 Windows srt 不支持 | 参考可用性检测，不默认移植多后端 | 工具边界；srt／bwrap 等可选依赖，中高；平台兼容 |
| OH16 工具权限 | [checker.py][oh-permissions]：`PermissionChecker.evaluate`；[query.py][oh-query]：`_execute_tool_call` | 敏感路径、工具／路径／命令规则、Pydantic 输入校验、确认 | 强烈推荐统一入口；允许名单早于普通规则／Plan 的优先级不照搬 | 工具边界；校验与策略，中高；权限和契约 |
| OH17 异步 Loop | [query.py][oh-query]：`run_query`；[query_engine.py][oh-query-engine]：`submit_message` | async streaming、调用执行、重试状态和结束 | 参考接口与事件；C 同步内核可保留 | 原样复制属大改；async 生命周期，中高；并发 |
| OH18 Swarm 生命周期 | [in_process.py][oh-in-process]：`InProcessBackend.spawn`、`shutdown` | asyncio Task、contextvars、取消控制、状态和完成回调 | C 已有短子任务；仅有收益时增强角色／取消，不复制整套 | 大改或局部边界；异步状态，中高；生命周期管理 |
| OH19 后端注册 | [swarm/registry.py][oh-swarm-registry]：`BackendRegistry` | 检测并注册多执行／终端后端 | 只参考小型后端接口；不引 tmux/iTerm 产品范围 | 外部；平台依赖较多，高；当前必要性低 |
| OH20 Agent 通信 | [mailbox.py][oh-mailbox]：`TeammateMailbox.write`、`read_all`、`mark_read` | JSON、锁、原子替换、已读状态、权限／关闭消息 | 当前不复制邮箱；文件通信不保证可靠投递或 exactly-once | 外部；消息顺序、重复、清理，高；协作机制 |
| OH21 团队管理 | [team_lifecycle.py][oh-team]：`TeamLifecycleManager`、`cleanup_session_teams` | 团队／成员文件、活动状态、资源清理 | 借鉴资源所有者和清理契约；防清理未保存工件 | 外部；锁、资源和孤儿回收，中高；资源管理 |
| OH22 后台任务 | [tasks/manager.py][oh-tasks]：`BackgroundTaskManager` | 内存任务／进程表、日志、停止、完成监听、部分重启 | 参考任务接口，不视为完整持久任务恢复；默认 Agent argv 凭据不可照搬 | 外部；进程、状态持久化，中高；任务系统 |
| OH23 事件与观测 | [stream_events.py][oh-events]：`ToolExecutionStarted`、`ToolExecutionCompleted`、`ErrorEvent` 等 | 类型化内存事件和进度 | 强烈推荐事件模型；另加任务关联、脱敏和持久化 | 边界；轻量数据类，中；追踪与排障 |
| OH24 Token／成本 | [cost_tracker.py][oh-cost]：`CostTracker.add`、`total`；[query.py][oh-query] 输出参数控制 | 已读类主要聚合输入输出 Token；有限输出与轮数策略 | 共享额度预留另行设计，不宣称已具备美元硬预算 | 模型边界；账本、并发与价格，中高；成本治理 |
| OH25 压缩／恢复 | [compact][oh-compact]：`auto_compact_if_needed`、`build_post_compact_messages` 等 | microcompact、collapse、Session Memory、摘要和状态附件 | 借鉴事实保留、工具配对及有限降级；不搬完整服务 | 上下文边界；摘要成本、状态和故障，中高；可靠性 |
| OH26 过长提示错误 | [query.py][oh-query]：`run_query`；[Issue #379](https://github.com/HKUDS/OpenHarness/issues/379) | prompt-too-long 后有限强制压缩；固定版本存在与 Issue 描述相符的提前返回条件 | 不照搬；应有有限重试、输入缩减和失败结果 | 模型／上下文边界；本轮仅静态核对，未运行复现 |
| OH27 大输出工件 | [query.py][oh-query]：`_offload_tool_output_if_needed`、`_record_tool_carryover` | 将大输出外置、保留工件／已读文件／活动信息 | 可借鉴“摘要＋产物引用”，防上下文挤占 | 工具／上下文边界；工件寿命、访问控制，中；可观测性 |

### 3.1 必须保留的审慎判断

- OpenHarness 未本机运行；源码功能存在不等于 Windows、容器或外部服务已验证。
- Docker 网络关闭与域名粒度控制不同；Worktree 与沙箱不同，额外挂载会改变边界。
- `evaluate()` 的显式工具允许优先于普通路径规则和 Plan Mode，应按 CoreCoder 需求重新定义授权顺序。
- `create_worktree()` 使用 `git worktree add -B`，回收包含强制移除；不能无审阅应用于用户分支和未导出工件。
- 后台任务日志和内存状态不是完整持久恢复；消息文件也不是分布式一致性保证。
- 默认 Agent 启动的部分代码把凭据放入 argv；后续不沿用，不记录实际凭据。
- #379 本轮仅静态核对，并未运行复现；不新增未验证的缺陷成功声明。

## 4. 其他参考项目矩阵

| ID／来源 | 源码与关键函数 | 已有实现／工程问题 | CoreCoder 可借鉴／不重复计算 | 复杂度与验证边界 |
| --- | --- | --- | --- | --- |
| MINI01 抽象 | [协议][mini-protocol]：`Agent`、`Model`、`Environment`；[default.py][mini-agent]：`DefaultAgent.step` | 决策、模型、动作环境分离，线性历史 | 小型 Environment Protocol，不改掉结构化工具内核 | 中；静态核对，非本机成功 |
| MINI02 限额 | [default.py][mini-agent]：`query`、`run` | 步数、费用、时间、格式错误上限 | 统一终止原因；费用检查可能被单次请求越过 | 中；不是精确硬封顶 |
| MINI03 轨迹 | [default.py][mini-agent]：`serialize`、`save` | 消息、模型／环境配置、exit_status、submission，finally 保存 | C Session 之外增加任务证据、失败工件 | 中；记录不等于恢复协议 |
| MINI04 Docker | [docker.py][mini-docker]：`DockerEnvironment.execute`、`_start_container` | docker CLI、bash、超时、环境序列化及清理 | 可替换后端、显式资源归属 | 中高；清理／平台／网络仍需运行验证 |
| MINI05 修复批量运行 | [swebench.py][mini-swebench]：`process_instance`、`get_sb_environment`、`update_preds_file` | 实例运行、环境、轨迹、patch submission 和预测文件 | 任务实例／结果／补丁分离 | 中高；产生补丁不代表通过独立评测 |
| MINI06 自动修复判定 | [default.py][mini-agent]＋[runner][mini-swebench] | Agent 结束／submission 与预测输出 | 明确独立验证器；不将模型退出等同修复成功 | 高；本轮未跑 SWE-bench |
| TRAE01 工具契约 | [tools/base.py][trae-tools]：`ToolCall`、`ToolResult`、`ToolExecutor.execute_tool_call` | 结构化成功／错误与 provider Schema | C 已有工具调用；新增结构化执行结果与错误分类 | 中；无须照搬全部 provider 类型 |
| TRAE02 并行及资源 | [tools/base.py][trae-tools]：`parallel_tool_call`、`sequential_tool_call`、`close_tools` | asyncio.gather、顺序执行、资源关闭 | C 并发已有，价值在生命周期及依赖选择 | 中；gather 本身不判断读写冲突 |
| TRAE03 修复执行 | [base_agent.py][trae-agent]：`execute_task`、`_finalize_step`、`_is_task_completed` | 步骤、工具反馈、反思与完成判断 | 参考阶段记录；独立验收不由完成话术替代 | 中高；未真实运行 |
| TRAE04 轨迹 | [trajectory_recorder.py][trae-trajectory]：`TrajectoryRecorder`、`save_trajectory` | 记录步骤、模型调用、工具消息与结果 | 任务／span 关联、脱敏、格式版本 | 中；持久日志不等于强事务恢复 |
| TRAE05 软件评测 | [run_evaluation.py][trae-eval]：`BenchmarkEvaluation.run_one_instance`、`run_eval`、`get_all_preds`；[文档][trae-eval-doc] | Docker 环境、patch 收集、生成／评测分离、独立 benchmark harness | 可信测试及产物验收，不默认全镜像／多语言 | 中高；未运行；指标不能挪用 |
| AIDER01 符号提取 | [repomap.py][aider-map]：`RepoMap.get_tags_raw` | tree-sitter 提取定义／引用，语言规则、缓存和回退 | Python AST 精简版或明确语言范围的 tree-sitter | 中；动态调用不完整，不称精确调用图 |
| AIDER02 Repo Map | [repomap.py][aider-map]：`get_ranked_tags`、`get_ranked_tags_map_uncached` | 图排序（PageRank）、Token 预算、文件／标识偏置、渲染 | 预算内仓库概览及候选排序，保留 grep 对照 | 中；缓存失效及解析依赖；不是向量检索 |
| AIDER03 上下文 | [base_coder.py][aider-coder]：`get_repo_map`、`get_repo_messages`、`format_messages` | 编辑文件、只读内容、地图与历史装配 | 统一预算和来源；不重写原始 Loop | 中；效果需消融，未本机验证 |
| AIDER04 Git | [repo.py][aider-git]：`GitRepo.get_diffs`、`is_dirty`、`get_tracked_files`、`commit` | ignore、dirty、diff、提交和跟踪文件 | 用户修改保护、基线、补丁范围 | 中；不默认自动提交／身份修改／推送 |
| AIDER05 修改反馈 | [base_coder.py][aider-coder]：`send_message`、`lint_edited` | 修改后 lint；auto_test 配置启用后测试，错误反馈并询问 | 可信命令与有界修复反馈；基础 edit 不计新增 | 中；模型测试不能作唯一裁判 |
| BOOK01 轻量持久记忆 | [appendix/nanocode.py][book-code]：`Memory`、`SaveMemory` | 文本便笺读取和覆盖持久化 | 机制易解释；只借鉴可读性 | 小；无成熟检索／来源／TTL，不能夸大 |
| BOOK02 工具／规划／压缩 | [appendix/nanocode.py][book-code]：`ToolContext`、`WritePlan`、`Agent._tools_for_mode`、`_compact_conversation` | 紧凑工具、计划模式、上下文实现 | C 类似能力已有，只辅助理解与设计比较 | 小到中；教学源码未本机运行，不当企业治理基线 |

## 5. 候选能力与参考来源映射

下列均为 CoreCoder 的拟议新增或优化，非已实现功能。岗位价值按现有材料归纳，详见 总体报告（历史原件仅本地归档）。

| 候选 | 建议 | 对应参考／源码 | 迁移边界 |
| --- | --- | --- | --- |
| SKILL.md／渐进披露 | 强烈推荐精简版 | OH01–05：[loader][oh-loader]、[SkillTool][oh-skill-tool] | 用户／项目来源；不把文本当授权 |
| 长期记忆／检索／持久化 | 推荐受限范围 | OH06–12：[manager][oh-memory-manager]、[schema][oh-memory-schema]、[search][oh-memory-search] | 轻量、可追溯、可失效；不默认向量库 |
| Worktree／Docker | 强烈推荐受限模式 | OH13–15：[worktree][oh-worktree]、[Docker][oh-docker]；[mini Docker][mini-docker] | 目录和安全分开；工具统一路由 |
| 权限／文件边界／Hooks | 强烈推荐优化 | OH16：[checker][oh-permissions]、[query][oh-query]；[Core Hooks][c-hooks] | 修改入口、重新审查优先级，Hook 本身受控 |
| Issue 输入与修复 | 推荐窄范围 | [mini runner][mini-swebench]、[Trae evaluation][trae-eval] | 任务快照和固定基线；不默认发布 |
| AST／符号／Repo Map | 推荐明确语言范围 | AIDER01–03：[repomap][aider-map]、[Coder][aider-coder] | 预算、缓存、行号证据；与 grep 对照 |
| 向量语义检索 | 值得考虑 | [aider Repo Map][aider-map]仅是结构检索对照，不是向量实现来源 | 本次未确认为这些项目相应向量链路；属于候选推断 |
| 持久任务／恢复／回滚 | 强烈推荐限定语义 | [OH tasks][oh-tasks]、[mini save][mini-agent]、[Core checkpoints][c-checkpoints]、[aider Git][aider-git] | 参考各局部机制，自行设计任务状态；不称上游提供全副作用事务 |
| 多 Agent／调度 | 值得考虑 | [Core AgentTool][c-subagent]、[OH InProcess][oh-in-process]、[mailbox][oh-mailbox] | 基础多角色已有；新增应证明收益及资源控制 |
| 轨迹／事件 | 强烈推荐 | [Trae recorder][trae-trajectory]、[OH events][oh-events]、[mini serialize][mini-agent] | 有任务关联、脱敏、顺序和持久化 |
| Token 预算 | 强烈推荐 | [mini query][mini-agent]、[OH CostTracker][oh-cost]、[Core LLM][c-llm] | 新增共享预留和未知价格策略；参考机制非精确账单硬限 |
| 测试闭环／修复评测 | 强烈推荐 | [aider feedback][aider-coder]、[Trae eval][trae-eval]、[mini runner][mini-swebench] | 生成和可信验收分离，保留基线及失败 |
| FastAPI／SSE／Web | 值得考虑薄层 | [OH events][oh-events]仅作事件契约参考 | 本次不是已验证的 CoreCoder Web 能力；拟议产品封装，不虚构参考实现 |
| 插件化扩展 | 推荐小接口 | [Core Tool][c-base]、[Core MCP][c-mcp]、[OH loader][oh-loader] | 不建设任意代码插件市场，不引新编排框架 |
| 完整 Swarm／多框架 | 暂不推荐 | [OH registry][oh-swarm-registry]、[team][oh-team] | 无业务和对照依据时复杂度超过收益 |

## 6. 许可、局限及文档验证边界

| 仓库 | 固定版本许可证 |
| --- | --- |
| CoreCoder | [MIT][c-license] |
| OpenHarness | [MIT][oh-license] |
| mini-swe-agent | [MIT][mini-license] |
| Trae Agent | [MIT][trae-license] |
| aider | [Apache-2.0][aider-license] |
| build-your-own-coding-agent | [MIT][book-license]，沿用既有许可审查 |

本轮未复制参考项目实现代码。未来实际复用需核查所用文件、依赖、语法规则、镜像、数据和模型许可，保留版权与必要声明。项目主许可证不自动覆盖第三方资源。

本次保存不重新运行测试、不调用付费模型、不刷新默认分支。文档检查验证文件、引用和一致性，不代表参考实现运行成功；既有测试及模型证据来自复现报告，所有未实测推断继续标明。

## 7. 固定版本来源索引

以下为矩阵各功能的实际源码／文档目标。引用使用完整固定 Commit，避免默认分支变化。

[c-agent]: https://github.com/he-yufeng/CoreCoder/blob/8844c683af626ceef03ad31e6d34a9c234fc540b/corecoder/agent.py
[c-llm]: https://github.com/he-yufeng/CoreCoder/blob/8844c683af626ceef03ad31e6d34a9c234fc540b/corecoder/llm.py
[c-tools]: https://github.com/he-yufeng/CoreCoder/tree/8844c683af626ceef03ad31e6d34a9c234fc540b/corecoder/tools
[c-base]: https://github.com/he-yufeng/CoreCoder/blob/8844c683af626ceef03ad31e6d34a9c234fc540b/corecoder/tools/base.py
[c-todo]: https://github.com/he-yufeng/CoreCoder/blob/8844c683af626ceef03ad31e6d34a9c234fc540b/corecoder/tools/todo.py
[c-mcp]: https://github.com/he-yufeng/CoreCoder/blob/8844c683af626ceef03ad31e6d34a9c234fc540b/corecoder/mcp.py
[c-mcp-http]: https://github.com/he-yufeng/CoreCoder/blob/8844c683af626ceef03ad31e6d34a9c234fc540b/corecoder/mcp_http.py
[c-session]: https://github.com/he-yufeng/CoreCoder/blob/8844c683af626ceef03ad31e6d34a9c234fc540b/corecoder/session.py
[c-context]: https://github.com/he-yufeng/CoreCoder/blob/8844c683af626ceef03ad31e6d34a9c234fc540b/corecoder/context.py
[c-hooks]: https://github.com/he-yufeng/CoreCoder/blob/8844c683af626ceef03ad31e6d34a9c234fc540b/corecoder/hooks.py
[c-checkpoints]: https://github.com/he-yufeng/CoreCoder/blob/8844c683af626ceef03ad31e6d34a9c234fc540b/corecoder/checkpoints.py
[c-permissions]: https://github.com/he-yufeng/CoreCoder/blob/8844c683af626ceef03ad31e6d34a9c234fc540b/corecoder/permissions.py
[c-subagent]: https://github.com/he-yufeng/CoreCoder/blob/8844c683af626ceef03ad31e6d34a9c234fc540b/corecoder/tools/agent.py
[c-bash]: https://github.com/he-yufeng/CoreCoder/blob/8844c683af626ceef03ad31e6d34a9c234fc540b/corecoder/tools/bash.py
[c-tests]: https://github.com/he-yufeng/CoreCoder/tree/8844c683af626ceef03ad31e6d34a9c234fc540b/tests
[c-review]: ../../research/agent_project/2026-11-28_01/corecoder_review.md
[c-license]: https://github.com/he-yufeng/CoreCoder/blob/8844c683af626ceef03ad31e6d34a9c234fc540b/LICENSE
[oh-loader]: https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/skills/loader.py
[oh-frontmatter]: https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/skills/_frontmatter.py
[oh-skill-types]: https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/skills/types.py
[oh-registry]: https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/skills/registry.py
[oh-skill-tool]: https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/tools/skill_tool.py
[oh-memory-manager]: https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/memory/manager.py
[oh-memory-schema]: https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/memory/schema.py
[oh-memory-scan]: https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/memory/scan.py
[oh-memory-search]: https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/memory/search.py
[oh-memory-paths]: https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/memory/paths.py
[oh-session-memory]: https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/services/session_memory/__init__.py
[oh-query-engine]: https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/engine/query_engine.py
[oh-worktree]: https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/swarm/worktree.py
[oh-docker]: https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/sandbox/docker_backend.py
[oh-adapter]: https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/sandbox/adapter.py
[oh-path]: https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/sandbox/path_validator.py
[oh-permissions]: https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/permissions/checker.py
[oh-query]: https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/engine/query.py
[oh-in-process]: https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/swarm/in_process.py
[oh-swarm-registry]: https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/swarm/registry.py
[oh-mailbox]: https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/swarm/mailbox.py
[oh-team]: https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/swarm/team_lifecycle.py
[oh-tasks]: https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/tasks/manager.py
[oh-events]: https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/engine/stream_events.py
[oh-cost]: https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/engine/cost_tracker.py
[oh-compact]: https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/services/compact/__init__.py
[oh-license]: https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/LICENSE
[mini-protocol]: https://github.com/SWE-agent/mini-swe-agent/blob/04d809ceab9df28f9adaed044884180159172930/src/minisweagent/__init__.py
[mini-agent]: https://github.com/SWE-agent/mini-swe-agent/blob/04d809ceab9df28f9adaed044884180159172930/src/minisweagent/agents/default.py
[mini-docker]: https://github.com/SWE-agent/mini-swe-agent/blob/04d809ceab9df28f9adaed044884180159172930/src/minisweagent/environments/docker.py
[mini-swebench]: https://github.com/SWE-agent/mini-swe-agent/blob/04d809ceab9df28f9adaed044884180159172930/src/minisweagent/run/benchmarks/swebench.py
[mini-license]: https://github.com/SWE-agent/mini-swe-agent/blob/04d809ceab9df28f9adaed044884180159172930/LICENSE.md
[trae-tools]: https://github.com/bytedance/trae-agent/blob/e839e559ac61bdd0e057c375dd1dee391fee797d/trae_agent/tools/base.py
[trae-agent]: https://github.com/bytedance/trae-agent/blob/e839e559ac61bdd0e057c375dd1dee391fee797d/trae_agent/agent/base_agent.py
[trae-trajectory]: https://github.com/bytedance/trae-agent/blob/e839e559ac61bdd0e057c375dd1dee391fee797d/trae_agent/utils/trajectory_recorder.py
[trae-eval]: https://github.com/bytedance/trae-agent/blob/e839e559ac61bdd0e057c375dd1dee391fee797d/evaluation/run_evaluation.py
[trae-eval-doc]: https://github.com/bytedance/trae-agent/blob/e839e559ac61bdd0e057c375dd1dee391fee797d/evaluation/README.md
[trae-license]: https://github.com/bytedance/trae-agent/blob/e839e559ac61bdd0e057c375dd1dee391fee797d/LICENSE
[aider-map]: https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/repomap.py
[aider-coder]: https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/coders/base_coder.py
[aider-git]: https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/repo.py
[aider-license]: https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/LICENSE.txt
[book-code]: https://github.com/optimalone/build-your-own-coding-agent/blob/5ad39f96619b2c3836d630e3e78b050cd4a0ee04/appendix/nanocode.py
[book-license]: https://github.com/optimalone/build-your-own-coding-agent/blob/5ad39f96619b2c3836d630e3e78b050cd4a0ee04/LICENSE
