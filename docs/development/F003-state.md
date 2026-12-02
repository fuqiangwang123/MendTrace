# F003 SQLite状态基础实施记录

本轮范围：按唯一队列推进F003基础，基础远端门禁后再推进F004/F005；F003.6保持后置于F007/F008。
不修改任务依赖、不把文件Session或owner清单当作SQLite任务状态真源。

## 实施顺序

1. F003.1：标准库SQLite、外键、短事务、版本及迁移checksum；拒绝未知/损坏数据库，不破坏性降级。
2. F003.2：TaskSpec导入、合法状态机、乐观row_version；输入版本与状态CAS版本分开。
3. F003.3：先持久化意图再执行，结果关联及幂等检查，未确认结果保持unknown。
4. F003.4：租约/心跳/持久取消与终态竞争测试。
5. F003.5：恢复检查协议及CLI只读检查；不自动重放未知副作用。
6. 基础集中回归、审查、安全检查和远端CI；整体F003仍等待.6的真实资源联调。

## F003.1设计与学习

输入是控制面数据库路径，输出是已核验版本的数据库和独立事务连接。数据库不能放入目标执行快照。
database.py负责连接、busy timeout、外键和事务；migrations.py定义版本1建表及checksum。
每个事务新建连接，不跨线程共享；BEGIN IMMEDIATE串行竞争写入，失败ROLLBACK，finally关闭连接。
不在事务中等待模型、进程或审批。PRAGMA user_version和迁移账本同时提交，失败保留原库。

repositories关联原仓库身份；tasks保存当前输入版本与独立row_version；task_versions冻结输入JSON/hash。
actions关联任务和调用ID/顺序；execution_leases保存owner及心跳；审批请求/决定及session_links各有独立表。
外键阻止孤立动作；SQL CHECK限定状态和值域，业务合法转换还需F003.2执行，不能仅靠CHECK判断。

SQLite事务只能保证库内事实一致，不能回滚外部Shell。迁移基础通过不代表动作恢复已经完成。
测试使用真实临时SQLite文件，包括重开、外键、回滚、未来版本、checksum和DDL篡改及迁移中断。
手动运行：python -m pytest tests/unit/test_database.py -q。
断点：Database._migrate、Database.transaction。后续结果以实际测试及唯一任务队列记录为准。

面试：为何不用JSON？需要关系、事务和并发约束。为何独立row_version？输入版本与状态变更次数含义不同。
为何检查迁移checksum？相同版本号不代表执行过相同DDL；不能在旧库上悄悄替换迁移。

2026-12-02环境更新：用户已安装Docker Desktop；本轮docker version已实际连通desktop-linux的Linux引擎（Client/Server 29.10.1）。引擎可用不等于业务容器验收通过。后续连续运行先核验引擎，再按依赖恢复Docker待验收任务并执行对应镜像、挂载、资源限制和独立验证；失败保留PENDING_DOCKER_VERIFICATION及真实原因，其他无依赖任务继续。未实际补测前不改业务完成状态，不伪造通过、不采用宿主回退；不自动安装Docker/WSL、不改系统环境，不操作桌面定时任务，不增加付费服务。

## 生命周期、动作和租约实现

TaskStore.create把TaskSpec及hash以短事务写入tasks/task_versions，重复相同输入幂等，冲突输入拒绝。
transition按lifecycle.TRANSITIONS检查合法边并比较row_version，取消请求也推进该版本；终态不自动重开。
verified仍保留给F008独立Verifier，当前公开状态入口拒绝直接提交verified。
begin_action先提交running意图；finish_action核对task/action/tool_call三重身份，重复相同结果幂等，冲突拒绝。
未确认动作阻止下一动作、恢复执行及lease释放；重启不会从模型文本推断成功。
lease带递增generation；释放再获取不能复用旧token。过期不代表进程死亡，不自动接管，等待资源Inspector。
request_cancel是独立持久事务，运行者后续动作检查取消标记；实际资源关闭属于F007/F008后端联调，当前不冒称完成。

RecoveryService.inspect只读核对workspace owner、冻结输入、完整候选集合/范围/布局及hash；记录candidate_hash。
默认无Inspector时返回资源检查不可用；未确认动作、现存owner和取消请求都不放行。
FakeInspector仅测试协议，不证明真实容器恢复，不触发模型/进程、不导出工件。
CLI：先task register --task-id <ID> --managed-root <托管根> --database <控制面SQLite>登记既有F002冻结任务，
再task show/cancel使用同一database；task resume必须--inspect，只检查、不重放。
旧F002工作区show未指定database时仍展示资源owner；指定database时读任务真源，不混淆两种状态。
数据库不可置本任务资源根内；旧工作区不会从Session自动猜测导入。

### 输入输出、取舍和调试

输入为冻结TaskSpec、预期版本、Lease和ToolResult；输出是持久行、动作ID或明确冲突。
调用链：CLI→TaskStore/RecoveryService→Database.transaction→SQL提交→返回事实，不在事务中调用外部执行者。
CAS决定并发状态竞争赢家；generation封住已释放token；资源仍可能活着，所以TTL不能替代Inspector。
Python知识：frozen dataclass承载token，contextmanager保证回滚/关闭，Protocol约束后端检查接口。
断点：TaskStore.transition/_lease/begin_action/finish_action、RecoveryService.inspect。
测试涵盖完整10×10迁移矩阵、冲突、取消、重复结果、过期租约、两个独立进程抢占和真实Git工作区检查。
实际自审补上unknown动作阻止继续执行的限制，保持原Session/Undo行为；未来事件事务由F005增加，当前不宣称审计已实现。
面试：租约过期能否抢占？不能，外部动作未必终止。为何动作提交幂等还要拒绝重复调用？幂等记账不等于外部写入可重放。
练习：创建临时任务并取消，重开数据库查看取消标记；构造旧row_version确认状态不变。

审查补充：Agent可显式绑定task_store/task_id，在模型、压缩和工具入口检查持久取消；默认chat保持兼容。
TaskStore持久保存观测到的基线集合和Session ID关联；终态恢复建议明确拒绝。
首轮全量820 passed、2 skipped、1 deselected（227.27秒）；构建/Twine/分发及安装wheel检查通过，45源码一致。
上述补充针对性185 passed，静态检查修复后通过；最终全量正在执行，不冒用首轮结果。

最终基础集中验收：822 passed、2 skipped（Windows平台）、1 deselected（付费live），244.77秒。
Ruff/compileall/pip check/demo/工程门禁通过；构建/Twine/分发隐私检查通过；安装wheel的45源码一致、资源测试43 passed/1 skipped。
持续开发Skill官方校验通过；初次Windows默认GBK读取失败，显式UTF8复核通过，未改系统编码。
保留HTTP测试服务stderr及anyio测试重写警告。SQLite使用真实文件/独立进程；容器测试未运行，待PENDING_DOCKER_VERIFICATION。

F003基础远端验收：源码41f23fe9a6606340e8870f17b17b9d94033d0d75，[CI 46643143559](https://github.com/fuqiangwang123/MendTrace/actions/runs/46643143559)全部15项成功，远端SHA一致。F003.1—.5及foundation门禁COMPLETED；整体F003仍IN_PROGRESS，.6后端联调/Docker待补。下一项F004.1。

## F003.6：真实后端有限恢复（2026-12-02开发中）

F007与F008完整远端验收已经通过，现接入`tasks/read_recovery.py`、`RecoveryService.resume`、原DockerRecoveryInspector与task resume CLI。沿用当前六次SQLite迁移及原DDL/checksum，不新建第二事实源，不从Session猜测执行成功。

输入是既有Task/Workspace、明确的expected_version、当前candidate_hash与新的owner；输出是新的fenced Lease。恢复只适用于已确认成功的read_file/glob/grep历史：核对规范化Operation SHA、冻结输入/版本/能力、工具结果身份与全部工件hash，真实Docker容器必须已经移除且无未登记/外来资源；活动owner、unknown读写、普通命令、验证动作、终态、取消、坏Profile/工件和变化的候选均拒绝。文件保留，旧动作与结果不被改写。

调用链：CLI/API→RecoveryService.inspect核对Git/范围/指纹→确认原lease已释放/过期与成功只读工件→DockerRecoveryInspector真实查询→再次检查候选与任务版本→短SQLite事务核对lease全行/动作/资源快照→generation递增、row_version推进、审计原子提交。网络与容器查询不持数据库事务；审计失败时新lease与状态一起回滚。旧generation不能再发布结果，F008补强的候选提升事务同样拒绝旧执行者。

CLI默认`task resume --inspect`保持离线只读；显式`--docker-executable <绝对路径> --docker-endpoint <本机端点>`增加真实资源观测。`--retry-readonly --expected-version <N> --candidate-hash <SHA>`只完成有界恢复并释放新lease，输出executed_or_replayed_actions=0，不调用模型或工具。后续正常task run仍走原准入、预算和独立Verifier，不重复旧call_id。缺Docker返回结构化ExecutionUnavailable/退出2，不回退宿主。

设计取舍：每Task最多三次只读恢复；现有ready/running保持原态，合法blocked→ready恢复会推进row_version。没有可靠证据的写入或Shell不自动继续，已完成验证/模型修复循环也不在此有限恢复范围；TaskController.resume保留只读检查。Session检查显示VALID/UNVERIFIED/ABSENT，恢复API不直接加载其历史或切换模型。SQLite事务不提供任意外部动作exactly-once。

已运行：首批10项真实Docker57.37秒；CLI/次数上限/重复调用3 passed（27.91秒）；真实数据库状态/迁移/事件141 passed（23.97秒）；离线CLI8 passed（15.96秒）。新增重复ID测试曾误用异常断言（1 failed、2 passed），真实Dispatcher契约是结构化denied；已改为严格检查固定拒绝原因、容器零启动、动作/结果不变后重测通过，失败日志保留。扩大Docker与全量/打包/远端验收尚未完成，不据此标COMPLETED。

学习与调试：dataclass Lease是owner+generation的值对象；Protocol只定义可信Inspector接口，实例是否真实执行Docker仍需集成证据。SQLite短事务里的CAS防止两个恢复者同时获租约；Task row_version还会随取消改变。断点设在resume_readonly的两次快照、Inspector.observe和事务内current!=old检查；只用合成临时仓库，不展示真实密钥或私人Session。

面试：为什么TTL到期还需查Docker？时钟到期不能证明进程停止；先观察实际资源再fence旧执行者。为什么不把unknown写成failed后重跑？外部写可能已经发生，改标签不能消除副作用；这里保留文件和原记录并阻塞。为什么只读也限制三次？避免故障下无限续租/重试，后续需要显式诊断。恢复为何不加载Session就继续？历史只能作提示，不能授予lease、工具权限或verified。

F003.6集中本地验收：扩大真实Docker28 passed（239.11秒）；审批边界1 passed（7.65秒），恢复blocked只读任务不批准待处理写入；最终镜像sha256:c8696631c49175d4d88fb46e45afb4ac0a02d275008f0ec1a962d015b2733869复核3 passed（39.05秒）。软件全量1217 passed、58 skipped（56项指定Docker已另验+2项Windows平台）、1 deselected（529.39秒）；新增审批用例在全量采集后独立补验。构建/Twine/分发通过（262项sdist/97项wheel），92个Python源码一致、wheel资源43 passed1 skipped（14.91秒）。Ruff/compileall/pip check/demo/工程门禁通过。专门代码与测试质量审查补强了损坏资源Profile/Operation错误及实际资源移除要求；未知读写/命令/验证不自动重放，原动作/文件/预算保留。完整功能远端CI尚待，不提前COMPLETED。

远端验收：源提交`80ae5446837a20e11233b5c145aa24fa30b7cc5c`，[CI 46875569556](https://github.com/fuqiangwang123/MendTrace/actions/runs/46875569556)全16项通过（Linux/macOS/Windows × Python 3.10—3.13、lint、打包与工程门禁）。真实远端develop SHA已核对；main未合并。

最终CI46875569556源80ae544：15项首次成功，macOS3.12未获得hosted runner而cancelled，平台注释确认arm64容量限制，无执行步骤；仅重跑该项后同源同run最终16/16成功。实际GitHub develop SHA一致；F003整体COMPLETED，.6 Docker状态VERIFIED，foundation历史证据保留，未知动作不重放、main未合并。
