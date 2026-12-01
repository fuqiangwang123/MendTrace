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
