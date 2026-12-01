---
name: continuous-development
description: Execute or recover one authorized MendTrace subtask with an OS writer guard, durable checkpoints, strict review/testing and normal develop backups; never pretend a schedule exists.
---

# continuous-development

读取AGENTS/PROGRESS/PLANS、task_index权威queue、workflow及当前规格。全部正式任务已持续授权；
常规设计自行保存后实现，代码和测试质量专门审查后修复，不要求逐项人工确认/额外人工试运行。
保留同步Loop/SQLite真源/Docker独立验证/人工确认Memory语义；PACK编号只作需求来源。

先核验Git/remote/用户修改/当前执行者，按workflow启动scripts/development_guard.py hold，
保持该终端会话到本轮结束。忙则结束，不抢锁；在关键步骤保存匹配run ID的原子checkpoint。
先恢复IN_PROGRESS/待备份或CI的REVIEW_REQUIRED，否则选择依赖全部COMPLETED的已授权任务。
无法判定dirty归属不覆盖、不reset/clean/stash；未知副作用不重放。技术阻塞可转其他独立就绪任务。

每轮一个有界子任务：已有实现验证→保存设计→测试/增量实现→集成回归/适用评测→代码及测试质量审查→
修复/重测→中文学习文档→队列/PROGRESS→真实commit/普通push Public远端develop→CI核验。
无证据不标COMPLETED，不放行失败依赖，不自动merge main/force/改历史/可见性。
不建平行队列，提交SHA不能自引用。结束发送release并确认持锁进程退出。

只使用ChatGPT Plus内Codex额度，固定GPT-6.1 Sol；真实动态切换不可验证时统一High。
建议四级强度仍可记录，实际不可读UNVERIFIED，不伪造配置。禁止额外Credits/充值/API Key模型调用/
套餐升级/其他账号规避；限额时落盘结束，不高频重试，后续真实触发才恢复。

每6小时唯一任务需经支持入口创建/复用，服务ID或客户端真实保存状态才能称已配置；实际首轮/权限须另有执行证据。
当前工具不可创建时给出一次性客户端步骤，不私写客户端数据库或另建API/OS调度器绕行。
不因普通细节询问；重大安全/破坏性/未授权费用/凭据/架构冲突只暂停受影响项。
