# MendTrace 完整开发方案（阶段七）

状态：阶段七业务方案已确认，F001—F012均已完成远端验收，最终系统检查与证据见PROGRESS和系统验收文档。当前事实以PROGRESS及唯一任务队列为准，本文保持目标范围与38条依赖；未自动合并main或发布Release。

## 1. 定位、场景与当前事实

MendTrace 基于 CoreCoder 的通用 Coding Agent 内核，面向固定版本 Python Git 仓库，执行“可复现输入→诊断→授权补丁→独立验证→证据交付”。CLI 是主入口；Issue 本地快照、失败测试、离线 CI 日志是同一任务的输入渠道。环境或授权不足时输出只读诊断，不声称自动修复完成。

| 身份 | 确认值 |
| --- | --- |
| 名称 / 包 / CLI | MendTrace / `mendtrace` / `mendtrace` |
| 工程目录 | 当前仓库根目录 |
| 个人仓库 | <https://github.com/fuqiangwang123/MendTrace> |
| 原始源码 | [CoreCoder 固定基线](UPSTREAM.md) |
| 原始版本 | v0.23.0 / `8844c683af626ceef03ad31e6d34a9c234fc540b` |
| 开发 / 执行 | Windows + PowerShell + VS Code + Python；本地 Docker Linux 执行面 |
| 新工程初始版本 | 0.1.0；上游 0.23.0 独立记入 UPSTREAM.md |

原始基线有26个运行Python文件。当前独立开发基线保留代码与许可，旧Git完整历史已在仓库外备份，不导入新仓库。历史完整离线测试 508 passed、2 skipped；首次 506 passed、2 failed、2 skipped 的记录保留。实际模型只验证过最小 read_file 和流式链路，未形成真实模型仓库修复率。脚本模型读改测演示是工程链路证据，不是模型效果。原核心 tracked 文件未改，已有未跟踪 `.vscode/` 教学配置。下一阶段不得将其指向本地报告的配置直接发布。

本轮不重复选型、全量参考调查、原始复现、招聘或付费实验。原始证据见 复现报告（历史本地证据未公开）。

## 2. 最终范围

保留上游同步 Loop、Function Calling、工具注册、Plan/Todo、MCP、Session、三层压缩、Hooks、文件 Checkpoint/Undo、工具审批、Subagent、工具线程池、流式输出、usage/费用、重试/fallback 和读搜改/Shell 原语。完整去重见 [功能矩阵](docs/development/final_feature_matrix.md)。这些不算首次新增贡献。

优化包括：结构化结果、参数和路径验证、审批作用域、可信扩展装配、任务归属、预算和事实保持、超时资源回收、证据捕获。通用 `chat` 保留上游能力；受控 `task` 必须经过新控制链。受控第一版顺序执行动作、默认不装配 AgentTool、未知 MCP 或仓库 Hooks，保留这些能力不等于在修复模式默认开启。

### 2.1 确认功能及新旧编号

| ID | 功能 | 优先级 | 阶段六旧 ID | 规格 |
| --- | --- | --- | --- | --- |
| F001 | 结构化工具结果与参数校验 | P0 | F02 | [规格](docs/specs/F001-structured-tool-results.md) |
| F002 | 任务契约、Git 基线与独立 Worktree | P0 | F01 | [规格](docs/specs/F002-task-git-workspace.md) |
| F003 | SQLite 任务状态、取消与有限恢复 | P0 | F05 | [规格](docs/specs/F003-task-state-recovery.md) |
| F004 | 统一工具分发、路径策略与审批 | P0 | F03 | [规格](docs/specs/F004-tool-policy-approval.md) |
| F005 | 持久事件、审计、工件与报告 | P0 | F06 | [规格](docs/specs/F005-events-artifacts-reports.md) |
| F006 | 上下文预算、任务事实与模型恢复 | P0 | F07 | [规格](docs/specs/F006-context-budget-model.md) |
| F007 | Docker 执行后端与资源生命周期 | P0 | F04 | [规格](docs/specs/F007-docker-execution.md) |
| F008 | 受控修复编排与独立验证 | P0 | F08 | [规格](docs/specs/F008-repair-independent-verification.md) |
| F009 | 冻结任务集、评测与失败分析 | P0 | F09 | [规格](docs/specs/F009-evaluation-failure-analysis.md) |
| F010 | 精简原生 Skills | P1 | F10 | [规格](docs/specs/F010-native-skills.md) |
| F011 | Python AST、符号检索与 RepoMap | P1 | F11 | [规格](docs/specs/F011-python-repomap.md) |
| F012 | 人工确认的长期 Memory | P1 | F12 | [规格](docs/specs/F012-confirmed-memory.md) |

编号按依赖重排，不改变阶段六 9 个 P0、3 个 P1 的范围。旧 JSON 的 F01—F17 继续保留历史含义，不机械替换。

### 2.2 条件扩展与不建议项

| 新条件 ID | 旧 ID | 内容 | 启动门槛 |
| --- | --- | --- | --- |
| X001 | F13 | 子任务角色/资源/取消、单多 Agent 对照 | 单 Agent 基线完成，确有协作需求 |
| X002 | F14 | 远端只读 GitHub Issue | 本地快照稳定、确需在线输入 |
| X003 | F15 | 候选测试生成 | 固定验证稳定，生成测试不作唯一裁判 |
| X004 | F16 | 薄 FastAPI/SSE、轨迹查看 | CLI 完整，有远程提交/查看需求 |
| X005 | F17 | 向量/混合代码检索 | grep/AST 明确不足且有对照收益 |

排除默认范围：完整 Web 工作台、WebSocket、Redis、默认 PostgreSQL、常驻 Swarm、文件邮箱、多终端、MendTrace产品自动 commit/push/merge/deploy、不透明自动 Skills 执行、自动永久 Memory。没有相应业务需求，不为技术名词增加基础设施。X 项没有实现授权和默认验收承诺。

## 3. 架构与共享工程契约

完整六图及接口在 [架构文档](docs/target_architecture.md)，依赖权威表在 [依赖文档](docs/development/feature_dependencies.md)。

### 3.1 模块与执行分层

Windows 控制面包含 CLI、LLM、策略、Git、SQLite、事件和报告。Linux 容器执行文件工具、登记命令和测试。模型凭据不进入执行面。Agent 继续使用原同步 Loop；TaskController 负责业务生命周期，Dispatcher 负责动作边界，不新增第二套推理循环。

保留 `Tool.execute(**kwargs)->str`；新增 `execute_result(context, **kwargs)->ToolResult`，文本由统一渲染器生成。只有实际结果能确定 status，不能用 Error 字符串猜测。未经结构化改造的工具在受控模式不被认定为成功。

`mendtrace` 和 `python -m mendtrace` 进入同一公共路由；`chat` 委托原 CLI，`repair_cli` 路由受控任务。G0 CLI 已增加可传 argv 的兼容接入；未来受控路由仍按规格新增，避免修改全局 sys.argv。迁移只维护一个包，不建 corecoder shim 和两套全局状态。

### 3.2 配置与信任

受控模式只读取进程环境、应用可信配置或显式 `--env-file`；不向目标仓库及其父目录搜索 `.env`。CLI 参数优先于显式可信配置，环境变量不被 dotenv 覆盖；不同时给出多个含糊配置来源。使用 MENDTRACE_* 命名，旧 CORECODER_* 只在 chat 兼容适配，来源仅标注变量名，不打印值。不得打印含密钥的配置 repr。

可信执行/验证 Profile 在控制面登记；仓库任务 JSON 仅引用其 ID，不能提供任意宿主命令、镜像挂载、网络或测试覆盖规则。Skill、Memory、Issue 都是不具授权能力的上下文材料。

### 3.3 存储和恢复

SQLite 是任务事实真源，大输出、patch、测试报告是有哈希的文件工件；JSONL/Markdown 为导出。任务、动作、审批、事件、LLM 尝试、派生索引与 Memory 分表。短事务、外键、版本化迁移、有限锁等待，网络和进程不置于数据库事务内。表结构与字段定义见架构与规格。

动作先落意图再执行，后写结果；中断窗口为 unknown。只读可有限重试，写入先比对哈希；未知 Shell 副作用不盲目重放。SQLite 事务不提供外部动作 exactly-once。Session 和文件 Undo 保留原语义，不承担任务数据库职责。

### 3.4 容器与验证

固定镜像及摘要；任务运行无网络、非 root、只读根、cap-drop、no-new-privileges；仅挂载任务快照、明确可写候选范围和独立临时目录。不得挂载 `.git`、`.env`、用户目录、Docker socket、控制数据库。基线只读，可写文件/目录独立覆盖，禁止覆盖保护资产。

保护性初值（待实机验证，可通过可信配置调整）：1 CPU、1 GiB RAM、128 pids、256 MiB 临时空间，单次命令 120 秒。输出捕获每动作 10 MiB、预览 16 KiB、每任务工件 100 MiB。它们不是性能指标；超限须记录，必要证据不完整不得 verified。

Docker 不可用时 F007/F008 集成阻塞；初始化、原回归和纯逻辑单测不阻塞。FakeBackend 只用于工程测试，不作为安全后端，不回退宿主执行不可信代码。Docker 参数与实际只读挂载/资源限制必须真实测试，特别是 Windows 文件共享和挂载语义。

可信验证由新的环境执行“固定基线+允许补丁+冻结测试/runner/config”，不能使用候选目录中可篡改的测试结论。基线须复现目标失败并记录回归通过项。零收集、异常 skip/xfail、测试集合变化、哈希变化、越界补丁和缺证据不得成功。不是绝对对抗恶意代码的安全保证。

### 3.5 模型、预算与评测

所有 LLM 调用（含摘要、重试、fallback）经过同一预算与尝试记录。关闭或计入 SDK 隐式重试，避免叠加。统计完整请求，包括 System、工具 Schema、任务事实和增强上下文。优先裁剪可选信息，再复用原压缩；授权/基线/验证事实从数据库重建。

真实调用默认关闭；显式启用并提供有限请求、Token、任务/请求超时。金额预算未知不自行设定，价格未知为 null。缺少可信价格时不能承诺金额约束；Token 估算和事后 usage 不是精确账单硬限。

初始 4 开发+4 固定评估合成题，另设故障夹具；人工标准补丁先校验题目，再脚本模型测试链路。真实模型和真实仓库评测分别准入，不把脚本或合成结果外推。逐任务保留结果、冻结分母，失败/阻塞/停止/取消/未知不事后剔除。

## 4. 功能开发顺序与实施门槛

G0 工程初始化是前置，不包装为业务功能。完成独立环境、包名/入口迁移、上游断言机械适配、基础 AGENTS/开发记录/CI、wheel 验证与许可记录后，首个业务功能是 F001。结果契约为状态、策略和验证提供依据，应先于 Worktree 的业务装配。

推荐落地顺序：F001→F002→F003→F004→F005→F006/F007→F008→F009→F010→F011→F012。

F006 与 F007 可独立开发；P1 解析/AST/Memory 存储可先纯单测，但运行集成需依赖通过、收益对照需 F009。F003 基础存储先做，实际恢复 Inspector 在 F007/F008 接入，不移除策略/执行验收。

每功能工作流：阅读规格与相关原代码→确认依赖状态→小范围实现→单元/集成/负向/回归→更新规格/ADR/开发记录→审查→按后续授权合并。出现架构变更需列原因、影响、建议并请用户确认，不通过实现暗改范围。

## 5. G0 初始化和后续功能验收

当前可运行命令、测试隔离、VS Code 配置和通用提示词见 [开发流程](docs/development/workflow.md)。G0 验收包括包/CLI/状态迁移、上游断言回归、Ruff/compile/pip check、独立 wheel 安装、资料完整性及发布前检查。

功能开发必须读取对应规格第20—24节的单元、集成、回归、手动体验与编号验收标准；不把文档完整或 Mock 测试通过作为真实 Docker/模型/修复效果验收。

## 6. 风险与授权边界

设计时点（2026-11-29）的边界：chat 沿用宿主执行模式，当时目标强制策略、容器、恢复与独立验证尚未实现。当前相关模块已经存在，实际验证状态以任务队列及本轮 docs/audit 报告为准；真实模型预算和任务数据准入仍需单独确认。环境不足不授权自动安装系统组件、宿主回退或付费调用。

公共文档、规格、来源和许可可随仓库分发；历史完整交接/学习/运行证据仅本地保存。G0不实现任何业务功能；开发工程的合格准备/子任务可按ADR0008自动commit及普通push develop，不自动merge main。G0 验收后首个可申请开发的功能为 F001。

## 7. 正式开发准备补充（2026-11-30）

用户确认保留阶段七并增量整合。正式任务仍F001–F012，9P0/3P1，38直接依赖不变；
新包PACK编号仅追溯，不另起队列。SQLite真源、Docker独立验证、同步Loop及确认Memory不降标。
[逐条映射](docs/development/requirement_mapping.md)覆盖重复/缺口/冲突及验收；
[任务索引](docs/development/task_index.md)是执行状态唯一真源；[workflow](docs/development/workflow.md)是公共规则。
现有规格第2节已补新需求，原26节/原验收保留。

准备阶段保存当前软件基线，不创建领域评测器/数据集；F009仍保留4+4题及独立故障集。
F003基础后续可消费，真实恢复.6待F007/F008联调，不据基础存储单测宣称整体完成。
2026-12-01用户已明确授权全部正式任务按依赖自动开发，execution_authorized=true；常规人工审核/额外监督试运行门槛取消。
首轮从F001.1开始；每6小时尝试一次，动态强度不可验证时统一GPT-6.1 Sol/High；真实任务ID和运行状态另据启动记录，不把授权写成已配置。

开发分支develop；正式Public远端fuqiangwang123/MendTrace已经用户确认，不再要求Private。
测试/审查/安全通过后真实commit并普通push develop，禁止force/历史重写/自动merge main/改可见性。
GPT-6.1 Sol固定，真实强度与建议强度分开；客户端自动调度未验不假装已配置。
上段为准备阶段历史边界；当前自动开发授权见ADR0009。不改全局环境、不设开发周期和期限，禁止超出Plus额度的额外付费。

## 8. 当前三级开发验收（2026-12-01）

范围仍为阶段七F001–F012、38条依赖、74子任务，SQLite真实数据源、结构化结果和Docker独立验证不变。
子任务：局部单测/必要集成→自审/安全→修复重测→进度/checkpoint→真实本地Commit，默认不全量回归、不Push；高风险扩大测试。
完整功能：全部子任务本地验收后，逐项需求验收、完整功能/集成/全量回归、适用评测/SQLite/Docker、
完整代码/测试质量/安全审查、修复重验、完整中文学习文档、进度/任务记录及Commit、普通Push develop与远端CI。
CI未成功不将完整功能标COMPLETED；子任务LOCAL_COMPLETED只表示本地验收并已提交。
全部功能：系统集成/全量回归/跨平台/性能/安全/Docker独立验证/Agent综合评测/打包/文档最终验收，禁止自动合并main。
F003.1–.5基础验收与F003.6后置恢复保持原阶段七门槛，基础门禁必须集中测试、Push并CI成功；不能以其替代F003整体完成。
本节和workflow取代历史“一子任务一次全量回归和Push”节奏；不改变功能设计、依赖和安全边界。
定时任务已由用户配置，本轮不创建、修改、暂停、删除或重新读取平台设置。固定GPT-6.1 Sol/High，仅Plus内Codex额度。

2026-12-02环境更新：用户已安装Docker Desktop；本轮docker version已实际连通desktop-linux的Linux引擎（Client/Server 29.10.1）。引擎可用不等于业务容器验收通过。后续连续运行先核验引擎，再按依赖恢复Docker待验收任务并执行对应镜像、挂载、资源限制和独立验证；失败保留PENDING_DOCKER_VERIFICATION及真实原因，其他无依赖任务继续。未实际补测前不改业务完成状态，不伪造通过、不采用宿主回退；不自动安装Docker/WSL、不改系统环境，不操作桌面定时任务，不增加付费服务。

## 连续调度策略（2026-12-02）

每次触发在同一guard hold会话中连续执行多个依赖就绪的工作单元，不再默认单轮一个子任务。单元之间重查Git/队列/源码，保存独立设计、测试、自审、本地Commit和checkpoint；完整功能仍集中验收、普通Push develop及核验CI，全部功能后最终系统验收。仅真实平台/额度/安全限制、无可执行任务或全部完成等真实停止条件结束；单个阻塞不妨碍无依赖单元。详细循环和停止记录见workflow。没有改变阶段七架构、38条依赖、74子任务、已有完成证据或桌面Automation。


## 2026-12-03：最终操作手册与人工验收准备

已新增[中文用户指南](docs/user-guide/00-START-HERE.md)、12例体验（10基础/2综合）与74子任务映射，独立夹具支持新目录恢复。未改正式74项/38依赖/业务完成状态。无真实模型请求；人工验收全部待本人。类型诊断139条未通过及审阅覆盖限制见docs/audit；工程测试、Git及精确CI以本轮TEST_VERIFICATION后续回执为准。main/Release未操作，专项压力不纳入当前个人原型验收。
