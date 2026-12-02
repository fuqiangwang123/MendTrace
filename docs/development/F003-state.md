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
