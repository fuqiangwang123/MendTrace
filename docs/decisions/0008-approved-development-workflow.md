# ADR 0008：保留阶段七、增量导入与开发备份授权

日期：2026-11-30。状态：用户确认方案一并明确要求实施前置准备。

## 背景与决定

新重建Prompt包与阶段七编号、依赖、隔离/存储门槛不同。以F001–F012和38条依赖为准，
增量整合；SQLite任务/事件真源、Docker独立验证、同步Loop、人工确认Memory不降低。
PACK仅来源，不建立第二队列。原始输入不上传，脱敏技术要求见需求映射。

正式远端为 https://github.com/fuqiangwang123/MendTrace.git ，Public由用户明确确认。
Private不再是push前提；不自行改变可见性。main保留验收版本，develop承载日常与未来串行自动开发。
用户已持续授权：合格、已测试、已审查、无敏感信息/缓存且身份/远端/分支正确的子任务，
真实Conventional Commit后普通push develop，无需重复询问。禁止force push、改远端历史、自动合并main。

此授权只改变Codex为MendTrace开发备份的流程，不给MendTrace产品新增自动commit/push目标仓库能力。
只读审查/教学Skill本身不获得写入权限。更高层与旧文件中的“未经允许不得push”由本次明确授权满足。

## 权威、模型与边界

任务索引queue JSON唯一维护执行状态；PLANS管范围，依赖JSON管图，PROGRESS管摘要。
GPT-6.1 Sol固定；Low/Medium/High/Extra High适用与真实核验见workflow。不改全局配置，
本地配置/缓存不证明当前运行模型；实际不可读记UNVERIFIED。不能选用时停止，不能换模型。

本次仅准备文档/规则/队列/Skills/CI与Git，不开发业务，不创建或启用定时任务。
业务试运行需后续授权；自动化需试运行用户验收及受支持的配置入口。无付费API、额度购买或系统设置改变。

## 风险、证据与复审

Public需扫描暂存内容/可达新增历史、禁止个人资料/私人学习/原始日志入库。
Commit、远端备份、CI结果分开记录；排队不算通过，失败不能当稳定版本。
原始交接保留历史语义，当前入口补充最新事实；任务恢复按Git/源码/测试而非旧聊天猜测。
见workflow、requirement_mapping和本地导入/验证证据。架构、授权范围、环境或真实客户端能力变化时复审。
