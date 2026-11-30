---
name: continuous-development
description: Resume and select one authorized MendTrace development subtask using the canonical queue, Git evidence and approved serial workflow; prepare unattended execution only after pilot acceptance.
---

# continuous-development

读取项目AGENTS、PROGRESS、PLANS、docs/development/task_index.md的queue、
docs/development/workflow.md及当前规格。queue是唯一任务状态源，PACK来源不可作为第二队列。
先核对真实Git/remote/用户修改/当前执行者与checkpoint；不能证明归属时REVIEW_REQUIRED。
模型必须GPT-6.1 Sol；按requested_effort核验实际配置，未知记UNVERIFIED，不假切换、不换模型。
权限/锁/强度不满足不执行。当前业务未授权，锁与恢复尚未试运行；此Skill不自动授权或创建定时任务。

沿用workflow互斥/恢复协议，优先恢复已授权IN_PROGRESS，否则选依赖已验收的最高优先级PENDING。
每轮一个有界子任务，用feature-development完成增量与验证，project-code-review规则审查，
agent-evaluation规则核验；不要创建额外会话或Agent。关键步骤保存本地checkpoint和queue。
不重放unknown副作用、不覆盖dirty、不reset/clean；中断后用实际代码/hash/测试判断，不只信文案。

合格子任务按用户持续授权真实commit、普通push已核验Public远端develop，流程见workflow；
不自动merge main、强推、改历史或可见性。实现、提交、备份、CI分别记录。
人工门槛/CI未过保持REVIEW_REQUIRED，不放行依赖。无可执行项、额度/环境/审批不足则停止并报告。
仅在用户后续授权并验收人工试运行后，才能通过受支持入口建立唯一调度；不写内部配置。
