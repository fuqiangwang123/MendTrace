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
