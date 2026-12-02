# F007 Docker 执行后端与资源生命周期

## 实施设计

沿用阶段七：Windows 控制面、SQLite 真源、Docker Linux 执行面。只实现一个真实 DockerBackend；Fake 只测逻辑，缺引擎/镜像/挂载能力返回 blocked，不在宿主回退执行目标代码。

按唯一队列 .1只读doctor → .2固定可信镜像 → .3只读基线及允许候选覆盖/路径 → .4可信Worker/登记命令 → .5双流工件/超时取消 → .6资源归属与恢复检查 → .7真实限制负向验收。所有工具实际操作经Backend；模型只引用command_id，不能提交任意Shell或Docker参数。

Worker安装到固定镜像可信目录，用python -I启动，候选目录不能shadow模块。基线复制时排除.git/.env/控制状态，整体只读；仅允许文件/目录独立覆盖可写，保护资产交叠拒绝。容器非root、无网络、只读根、cap-drop、no-new-privileges、有限CPU/内存/PIDs/tmpfs；不挂载Docker socket、个人目录或控制DB。可信构建依赖安装与业务运行禁网分开记录。

容器/动作归属和意图先入SQLite，实际资源ID及owner/task/input/generation标签必须核验；超时/取消仅清理匹配本任务的实际ID，不用全局prune或按模糊名称杀进程。命令stdout/stderr接F005流式捕获，Docker诊断不能伪装成正常工具输出。

文件编辑复用原唯一匹配/UTF8/EOL/原始字节算法，Worker只返回结构化事实；Windows单文件bind不支持把原子rename当作写入挂载点的方法，需要明确保留写前hash、备份与未知窗口，不宣称外部文件/SQLite跨系统原子性。独立验证使用另建干净环境，不能复用候选容器状态。

已完成环境预检：Docker Linux 29.10.1连通，Python基础镜像实际摘要7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34已缓存；只读基线+单文件可写覆盖、非root与无凭据继承在临时夹具验证有效。这只是环境准备，不表示本功能已实现或验收。

## 当前实现与局部验证

F007.1：DockerCLI显式查PATH绝对目录或可信exe，不使用Windows隐式cwd搜索；只接受本地unix/npipe端点并固定实际endpoint，不继承模型Key或DOCKER_HOST。doctor只读context/version/image inspect，拒绝远端或Windows引擎、可变镜像tag、缺镜像和坏元数据；不安装、不pull、不启动容器。isolation_verified固定false，不能把doctor成功写成限制验收。

doctor/原CLI组合91 passed，Ruff通过；真实python -m mendtrace doctor返回desktop-linux、Linux 29.10.1、available=true、isolation_verified=false。修正__main__传播main返回码，缺Docker时模块与console同为exit2，不虚假exit0；旧CLI/Session回归保持。实际受控文件/命令后端尚待后续子任务实现。

F007.2：ExecutionProfile/RegisteredCommand冻结镜像ID、资源和固定argv，SQLite v4登记profile内容hash，不改旧DDL；新任务仍只引用既有profile ID。复用原两键catalog，既兼容旧ID列表，也可接ID→定义map；旧列表只作准入，不能冒充运行时定义。profile变更/未知命令/敏感值/不支持镜像契约拒绝，事件与绑定同事务。

提供最小构建上下文的build_executor脚本、固定基础镜像Dockerfile与协议握手Worker。实际镜像sha256:e4e41a0fe4c022536a0a3d2f4580fd7592ae88c7d9fb640bb5a2a44007fc0342在非root/禁网/只读根下返回protocol=1、package=0.1.0；此时只实现握手和idle，不声称已有工具后端。构建依赖实际OpenAI3.62.2，宿主3.60.0；执行时镜像ID冻结，安装包不等于调用模型。

35项Profile/迁移/事件组合及33项模型故障/原TaskSpec回归通过，Ruff通过。容器首轮误纳入控制面Doctor假可执行文件夹具，因/tmp noexec得到7 failed/99 passed；保留原测试与断言，不放宽生产限制。按分层范围重验：Worker镜像内SDK/预算/配置/SQLite/Profile 94 passed，控制面Doctor另验通过；这些是实际容器环境证据，不代替F007.7完整限制验收。

F007.3：MountPlan从已核验Git基线构造只读执行树，排除控制目录/.git/.env和已知凭据值；允许路径使用新建独立副本覆盖，容器从不取得canonical Worktree的可写挂载。写回复用F002 apply_changes的hash/EOL/undo，用户并发修改、只读动作改源码、保护路径/硬链接等异常不回传，保留现场。空新文件与未写占位符区分；当前文件后端不自动回传删除。固定命令审批增加整个候选树hash前置条件，仍使用原Operation字段与唯一策略入口。

33项挂载/操作快照测试通过；真实Windows Docker的中文/逗号目录挂载、UID1000写允许副本、测试只读、.git不可见、F002带undo的回传均通过，原源码保持原字节。初始权限仅调整新建副本，使Linux UID差异不需要修改用户Worktree模式。未实现Worker操作/超时/恢复前仍不称完整后端完成。

后续执行采用每操作一个短生命周期容器，避免测试遗留后台子进程跨动作存活；Backend.start负责可信会话准入，execute登记实际CID并运行，close/取消只清理归属匹配的实际资源。不新增第二后端，不在宿主运行目标代码；代价是容器启动开销，整体依赖与独立Verifier边界保持。

F007.4：Worker协议固定字段/版本/ID/Scope/长度，拒绝未知操作与额外字段；文件读/搜索复用原算法，写/编辑复用F002唯一匹配/UTF8/EOL替换函数，在独立覆盖副本内写入，回传前校验。BackendTool将原Dispatcher的受控文件操作转交后端；run_command只接受登记ID，审批还绑定候选树hash，原raw bash/agent仍拒绝。未决/超时/取消后端结果使任务停止继续调用模型。Fake Backend只证明分发逻辑，不充当真实Docker证据。

首轮组合4 failed/46 passed，定位为Worker路径异常未转结构化denied和Windows搜索路径分隔符；实现修复后Worker/后端分发16 passed，Ruff通过，原断言保留。新固定镜像sha256:f92aa9adb8ddad5887218c3c60cb8c4a7dfd7fe39b0a9957179b0459166d3d78实际执行读取、编辑、CRLF保持、前后hash、测试写入拒绝、仓库mendtrace.py不shadow可信模块及F002回传，均通过。此时实际DockerBackend流捕获/资源恢复还待.5/.6实现，不能提前视为完整后端。


F007.5设计及实现：每个动作先提交SQLite v5资源意图，再create/start；精确标签含task/input/profile/generation/随机owner，清理先检查真实ID与全部标签，不prune。原迁移DDL与checksum不改。Worker控制JSON限1MiB仅在内存解码，正文脱敏后存工件；命令双流共用F005限额并持续排空。容器实际退出与CLI附件退出交叉核验，非零应用退出不是连接故障。超时/取消杀容器覆盖子进程、确认停止再删除；未知/清理失败使分发器阻塞，不继续模型调用。资源状态不可倒退、已绑定CID不可换绑，事件与资源事实同事务。

局部实际验证：32项数据库/事件/资源/分发测试通过；真实Linux Docker首轮5项通过（30.52秒），使用固定Worker镜像f92aa9adb8ddad5887218c3c60cb8c4a7dfd7fe39b0a9957179b0459166d3d78，读写与原仓库隔离、应用退出0/3、带子进程超时、持久取消及所属容器移除。扩展策略回归和资源CAS修正后重测中。专门审查发现并修正CLI非零退出误分类、错误工件DB上下文、CID换绑/状态倒退、标签不匹配时错误标记清理问题；不降低断言。尚不代表F007完整验收，真实OOM/网络/只读/凭据/跨平台及远端CI在.7补齐。

F007.6设计：读取SQLite资源与真实Docker对象进行对照；记录未确认、运行中、已退出、已移除和外来对象，任何daemon失败不视为已停止。恢复清理只针对原记录全标签一致的CID，不授予新执行权限、不重放动作、不根据租约超时自动接管；任务层有限恢复将在F003.6依赖F008后收尾。

F007.5修正后扩展策略/资源/后端回归42 passed（72.09秒），真实Docker重跑5 passed（26.19秒）；Ruff通过。准备独立本地Commit，不Push、不将完整功能标为COMPLETED。

F007.6实际Docker资源检查3 passed（13.86秒）：只读观测不改DB、live owner拒绝清理、模拟租约到期后按原标签清理真实sleep容器但未重放/完成动作、同task/input外来容器保持原状并阻塞。F007.7限制测试首轮1失败：非root检查/root路径时Python抛PermissionError，测试误以为exists应返回False。修正测试为实际读取必须被拒绝或不存在，保持隔离要求；未放宽容器权限、未删除断言。

F007.7真实限制四项修正后通过（16.13秒）：禁网/非root/不继承模型Key/只读根与工作区、不挂载.git/.env/socket/个人状态；双流22MiB输出捕获总量不超过10MiB且标记不完整/任务blocked；64MiB内存实际OOM、OOMKilled真实为true且不重试；PIDs=8实际EAGAIN、16MiB tmpfs实际ENOSPC。完整CI新增Ubuntu真实Docker必需门禁，原12平台矩阵/lint/package保留；普通矩阵Docker选测跳过不能作为隔离证据。新增Dockerfile进入sdist且分发检查要求存在。


## 中文学习：控制面、执行面与证据

背景：普通Python线程超时无法阻止目标代码留下子进程，工作树也不具备进程隔离。此功能把目标文件工具和固定命令放进Linux容器；Windows只做准入、授权、模型调度、证据和Git工作区管理。Docker引擎仍是可信基础设施，容器并非任意恶意代码的绝对安全保证。

输入是冻结TaskSpec、WorkspaceHandle、有效Lease、可信ExecutionProfile及经过审批的Operation快照。输出是结构化ToolResult、SQLite资源/事件记录和限额工件。profile只接受不可变镜像ID与预登记argv，模型只提供command_id。原chat的宿主工具模式仍保留，不能把它当受控修复入口。

调用链：Agent→ToolDispatcher.dispatch→PolicyEngine/ApprovalService→TaskStore.begin_action→BackendTool→DockerBackend.invoke→MountPlan.prepare→ResourceStore.plan→Docker create/inspect/start→可信Worker或固定命令→F005 capture_streams→验证实际退出/结果身份→F002 promote→确认停止并rm→TaskStore.finish_action。权限拒绝在启动前；数据库意图在外部副作用前；结果不明确时停住，不能再次执行同一call ID。

MountPlan读取冻结Git对象生成只读基线，允许路径使用新的独立副本覆盖。Worker在可信site-packages中以python -I启动，候选目录中的同名模块不能替换它。写入先核对原字节hash，复用F002唯一匹配/EOL处理；容器成功结果不能直接覆盖canonical，宿主仍检查候选树是否被用户并发修改。登记命令的覆盖层也只读，因此不能借pytest命令改候选源码或测试。

ResourceStore保存随机owner token、实际CID、任务/input/profile/generation。cleanup先发现完整标签集合，再inspect核对ID与标签，kill后重新观察Running=false，最后rm并确认不存在。DockerRecoveryInspector只读观测不会接管任务；cleanup_expired只能清理已过期且未换owner的真实资源，动作状态保持未确认。完整任务恢复是F003.6与F008后续集成，不能用租约过期替代资源证明。

Python知识点：dataclass(frozen=True)用于不可变Profile/Lease；Protocol定义单后端边界；subprocess参数列表避免Shell解释；双reader线程只排空stdout/stderr而非执行目标逻辑；SQLite事务把意图/事件一起提交；finally保证错误路径仍尝试归属核验和资源释放。数据库与Docker不具备分布式原子事务，因此显式保留planned/unknown窗口并支持真实资源对照。

建议VS Code断点：dispatcher.begin_action之后、docker.invoke中create之前、_validate_limits、_wait、_stop_owned_resource、inspection.observe以及paths.promote。检查operation_hash、candidate_hash、CID、owner token、实际HostConfig、captured完整性；调试不要把真实Key放在watch/日志中。

运行：先执行`mendtrace doctor`只读检查；开发者用`python scripts/build_executor.py --result-file <新文件>`构建可信镜像。真实测试需明确`python -m pytest tests/integration/test_docker_execution.py tests/integration/test_docker_inspection.py tests/integration/test_docker_limits.py --require-docker --docker-image-id sha256:<实际ID> --docker-endpoint <本地端点>`。Windows使用desktop-linux的本地npipe；Linux CI使用本地unix socket。没提供镜像的普通回归明确skip，指定Docker门禁缺配置/引擎则fail。

面试：为什么不用线程超时？线程不能可靠回收目标子进程，容器PID命名空间和kill提供任务级终止，再用实际inspect作证。为什么不直接挂载整个工作区可写？测试、Git元数据和控制状态可能被修改，因此基线只读、允许副本有限覆盖，回传再次检查。为什么退出码0不代表修复成功？这里只证明执行完成；F008还要独立环境、固定测试集合/资产与完整证据。为什么不用标签模糊删除？名字可碰撞，必须核对随机owner、CID与所有冻结标识，并拒绝未登记资源。

局限：每动作一个容器增加启动开销；文件工具当前不自动回传删除；没有远端/宿主回退执行面；网络禁用也意味着业务运行时不能临时装依赖。真实模型效果未测，离线/脚本测试不等于修复率。操作审计内容限额，超过限额停止而不默默丢失必要证据。镜像构建需要可信依赖网络，但业务容器运行禁网，两者不能混写。

最新源码镜像sha256:d75c7c2700aab47b3c07d7b2ce2406f60e984f97b244da21aa62399d9f52a2c3（wheel SHA c1fd81fc51ee6485537af242937a5f31ee8ce7ff1adff3fa79e8edf6aaa22c23）重跑全部12项真实Docker检查通过（56.51秒），JUnit本地保存。构建/Twine/sdist隐私检查通过；独立wheel80个Python文件字节一致，资源回归43 passed/1 skipped（14.67秒）。CI scope补充docker/，避免仅修改Dockerfile时漏掉真实隔离门禁。

F007完整本地验收：1124 passed、14 skipped、1 deselected（1129.57秒），证据.local/verification/run-g50dug7l；14跳过含12项opt-in Docker（已单独12/12真实通过）、Windows POSIX模式和resource模块各1，付费模型测试未选。Ruff/compileall/pip check/工程门禁/离线Demo全部通过。专门代码与测试质量复核包含身份/只读/取消/故障/配额/ownership/CAS，全部修正保留原有效断言。待精确源码SHA远端16项CI，未标COMPLETED。

远端验收：源提交`4730ad7bbc09d97e14c63ef97dd1022093743bba`，[CI 46819431712](https://github.com/fuqiangwang123/MendTrace/actions/runs/46819431712)全16项通过（Linux/macOS/Windows × Python 3.10—3.13、lint、打包与工程门禁）。真实远端develop SHA已核对；main未合并。

A4另行真实缺镜像验收1 passed（2.86秒）：固定不存在的sha256镜像导致任务blocked、资源意图为空，禁止宿主ReadFile执行的断言未触发，原文件字节未变。未关闭/卸载Docker或修改系统配置。

独立练习：在临时合成仓库登记一个仅打印cwd的固定命令，分别观察普通成功和1秒超时的资源事件；解释为何租约到期而容器仍运行时不能接管，核对原仓库、受保护测试与所属容器状态。不要用个人项目或真实凭据做实验。
