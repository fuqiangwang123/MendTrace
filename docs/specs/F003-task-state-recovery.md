# F003 SQLite任务状态、取消与有限恢复

状态：F003.1—.6及完整功能远端验收已通过，真实Docker补验完成；有限恢复范围与证据见docs/development/F003-state.md和唯一队列。优先级：P0。旧编号：F05。前置依赖：F001、F002。

## 1. 功能编号及名称

F003。持久任务事实、动作意图、执行租约与可审查恢复，不承诺任意副作用回滚。

## 2. 功能需求

重启后可查询任务、申请取消和检查恢复；单任务仅一个执行者；无法证明动作结果时记unknown而非猜成功或自动重放。


### 已批准的增量要求（2026-11-30）

补充PACK-F07：恢复前检查workspace/基线/diff/权限，覆盖旧版本、损坏记录、同时接管和取消；动作intent/result中断后保留unknown。文件Session兼容不替代SQLite；.6真实恢复在F007/F008后单独验收。

公共开发、Git和安全要求见 [workflow](../development/workflow.md)；逐条来源见 [需求映射](../development/requirement_mapping.md)。原第20–24节与上述补充均是验收要求；实现状态以任务索引和当前代码为准。

## 3. 实际工程问题

避免进程退出丢任务、重复执行写入、用Session历史冒充执行事实，以及多进程同时接管同一任务。

## 4. 用户使用场景

编辑完成但结果尚未写库时进程被终止；恢复先比对文件hash和动作工件，未知Shell停止待处理，不能从消息历史直接续跑。

## 5. 原项目已有实现

`../../mendtrace/session.py`保存消息；checkpoints.py保存文件字节；tools/todo.py清单；agent.py捕获中断并补工具消息。

## 6. 当前实现不足

没有独立任务状态、租约和unknown；reset/session恢复不恢复完整执行面。文件Undo不包含Shell、网络或外部服务副作用。

## 7. 参考项目及具体源码

[OH BackgroundTaskManager](https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/tasks/manager.py)、[Session Memory](https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/services/session_memory/__init__.py)，MIT。参考任务/资源/连续性字段；内存字典及文件摘要不作为持久事实源。

## 8. 技术选型及替代方案

标准库sqlite3、版本化SQL迁移；替代ORM/PostgreSQL/文件JSON。单机任务无需网络数据库，JSON不适合关联与并发迁移。

## 9. 推荐方案与理由

一个SQLite数据库分语义表，外键、短事务、乐观version与执行lease，线程不共享默认连接。迁移失败停止，不自动破坏性降级；DB不可写不启动新修改动作。

## 10. 新增文件

未来 `../../mendtrace/storage/database.py`、migrations.py；tasks/store.py、lifecycle.py、recovery.py；tests/unit/test_task_state.py、tests/integration/test_task_recovery.py。

## 11. 修改原有文件

未来repair_cli提供show/cancel/resume --inspect；Agent增加取消检查接入，Session以ID关联。Checkpoint不直接改为任务数据库。原参考源码不改。

## 12. 核心类、函数及接口

TaskStore.transition(task_id,expected_version,new_state)；begin_action/finish_action；acquire_lease/heartbeat/release_lease；request_cancel；RecoveryService.inspect/resume。RecoveryInspector协议由F007/F008补具体实现，基础存储可先独立验收。

## 13. 主要数据结构

repositories/tasks/task_versions/actions/approval_requests/approval_decisions/execution_leases/session_links。任务created/preparing/ready/running/verifying及verified/blocked/failed/stopped/cancelled；动作planned/running及succeeded/failed/denied/timed_out/cancelled/unknown。字段和状态图见 `../target_architecture.md` 第8节。

## 14. 完整调用流程

导入任务版本→创建记录→获lease→提交动作意图→外部执行→提交结果→迁移任务状态。取消请求单独事务写入；执行者检查后关资源。崩溃重启先检查lease和未知动作，再决定可重试读取/已确认写入/阻塞。

## 15. 与原模块关系

Loop仍处理消息；任务服务只处理生命周期。Todo是模型清单；Session是会话；Checkpoint是文件撤销。LLM和Context消费事实快照，不能通过摘要改库。

## 16. 新功能依赖

F001结果和F002任务身份。F004审批、F005事件、F006预算使用该存储。真实资源恢复依赖F007和F008的后置集成门槛，不形成基础模块循环依赖。

## 17. 实现步骤及独立子任务

F003.1迁移/外键；.2状态表和CAS；.3动作意图/结果；.4lease/心跳/取消；.5恢复检查协议；.6与F007/F008联调。迁移与状态测试先用临时数据库。

## 18. 异常与边界

锁等待有界，磁盘满/损坏明确报错；失效lease不能直接证明进程已死，先检查资源。unknown写入不能自动重试。终态重复取消返回already_terminal；取消和验证完成用CAS确定唯一终态，保留竞争事件。

## 19. 权限与安全

DB置控制面，不挂载执行容器；任务ID校验，不直接当路径SQL拼接。所有查询参数化，恢复不扩授权；不持事务等待LLM/审批/进程。

## 20. 单元测试

完整合法/非法迁移矩阵、CAS冲突、重复取消、重复结果提交、迁移版本不匹配、参数化SQL与事务回滚。

## 21. 集成测试

两个进程抢lease只一成功；故障注入意图提交后/执行后/结果提交前；重启保留unknown；用FakeInspector证明无副作用读取可重试，真实Inspector在F007后补测。

## 22. 回归测试

原Session保存/fork、文件Undo和中断补消息测试不削弱；DB失败不写verified，不删除任务现场。

## 23. 手动体验

实现后task show查看状态，task cancel申请取消，task resume --inspect展示动作和恢复建议；确认后才续跑。演示仅临时夹具，不用付费API。

## 24. 可执行验收标准

- F003-A1：非法迁移拒绝且原状态不变；同任务最多一个有效owner。
- F003-A2：重启后未完成动作不假成功、不盲目重放写入。
- F003-A3：取消可持久查询；终态竞争结果唯一。
- F003-A4：DB失败阻止新副作用；F007/F008联调前不声称真实容器恢复已完成。

## 25. 重要技术知识

事务、状态机、乐观锁、租约、幂等、未知结果与外部动作一致性。

## 26. 设计取舍与解释

能解释为何SQLite事务不覆盖Shell，为什么“保存会话后重跑”不是可靠恢复，以及如何测试崩溃窗口。
