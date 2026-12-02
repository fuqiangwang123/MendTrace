---
name: continuous-development
description: Continuously recover and complete dependency-ready MendTrace work units using the canonical queue and three-level local, feature and final acceptance gates with durable checkpoints and safe Git management.
---

# continuous-development

读取AGENTS/PROGRESS/PLANS、task_index权威queue、workflow及当前规格/实际源码。保留12功能/38依赖/74子任务、
同步Loop、结构化结果、SQLite真源、Docker独立验证和确认Memory语义；PACK仅来源。
先检查Git/HEAD/远端/用户修改及真实未解决CI故障；CI失败优先恢复，不删测试/降断言/关工作流。
按workflow启动一次OS guard hold，同一次连续运行跨所有工作单元共享，整次运行结束才释放；忙则退出，不抢锁。关键步骤原子checkpoint，不覆盖不明dirty或重放未知副作用。

调用select_task(queue["tasks"], queue.get("feature_acceptance"))，优先恢复IN_PROGRESS/REVIEW_REQUIRED。
子任务级：局部单测/必要集成、自审/安全、修复重测、进度/断点、真实本地Commit；默认不全量回归、不Push。
高风险扩大验证；实际Commit后才能LOCAL_COMPLETED，真实SHA写后续状态/本地证据，不造自引用。
同功能可消费本地验收依赖，跨功能需完整功能远端门禁；旧queue/checkpoint按workflow兼容，不建第二队列。
selection_phase=FEATURE_ACCEPTANCE时，集中核对全部需求和子任务，完整功能/集成/全量回归及适用评测/SQLite/Docker，
全代码/测试质量/安全审查、修复重验、完整中文学习文档、queue/PROGRESS/Commit、普通Push Public develop及远端CI。
CI失败/待验不得功能COMPLETED；LOCAL_COMPLETED不是远端功能完成。F003基础阶段仅走FEATURE_FOUNDATION_ACCEPTANCE，
F003.6恢复联调仍后置，不能借基础门禁完成整个F003。全部功能通过后做系统/跨平台/性能/安全/Docker/综合评测/打包/文档最终验收。
禁止force/main自动合并/改历史/可见性/泄露秘密；结束release并确认退出，不清除其他owner证据。

统一GPT-6.1 Sol + High，保持已配置强度，不擅切模型。只用Plus内Codex额度，禁止Credits/充值/升级/API Key或其他账号绕限额。
额度耗尽保存现场结束，未知余量/恢复时刻不编造，不高频重试。用户已自行配置定时任务，本轮不创建/修改/暂停/删除或读取其平台设置。
常规设计/审查不反复确认；重大安全/破坏性/未授权费用/凭据/架构冲突暂停受影响项。规则同步请求仅验证规则；后续已授权业务运行按上述三级机制执行。

2026-12-02环境更新：用户已安装Docker Desktop；本轮docker version已实际连通desktop-linux的Linux引擎（Client/Server 29.10.1）。引擎可用不等于业务容器验收通过。后续连续运行先核验引擎，再按依赖恢复Docker待验收任务并执行对应镜像、挂载、资源限制和独立验证；失败保留PENDING_DOCKER_VERIFICATION及真实原因，其他无依赖任务继续。未实际补测前不改业务完成状态，不伪造通过、不采用宿主回退；不自动安装Docker/WSL、不改系统环境，不操作桌面定时任务，不增加付费服务。

每次触发按workflow连续循环：恢复/选择→单元独立设计、测试、自审、安全、本地Commit、checkpoint→重新核验并选择下一单元。
不因一个子任务或完整功能完成退出；功能验收后仍可继续满足依赖的后续单元，跨功能门禁和最终系统验收不变。
CI等待有界查询，失败优先修复；一个单元阻塞先检查其他可执行项。仅真实平台限制、额度不足、安全/权限阻塞、无可执行任务或全部工作完成等真实停止条件才结束，保存现场并释放该guard。不得虚构额度/平台限制或以普通工作单元边界代替真实停止原因。
