# 持续开发启动记录与项目内执行约定

2026-12-01更新：用户已自行修改并保存“MendTrace持续开发”定时任务。本轮仅更新项目内部规则，
没有创建、修改、暂停、删除或读取平台任务配置；历史的频率/下次时间不作为当前已核验配置。
执行入口保持continuous-development Skill及workflow；固定GPT-6.1 Sol + High、同一项目/develop、OS排他锁和原子checkpoint。

项目内三级机制：子任务局部单测/必要集成、自审/安全、修复重测、进度和真实本地Commit，默认不全量回归/Push；
完整功能所有子任务本地验收后集中需求验收、完整功能/集成/全量回归、适用评测/SQLite/Docker、全审查和中文学习文档，
真实Commit/普通Push develop及远端CI，CI未成功功能不COMPLETED；全部功能后最终系统、跨平台、性能、安全、Docker、综合评测、打包和文档验收。
高风险修改提前扩大测试。LOCAL_COMPLETED不等于完整功能远端验收；74子任务、38依赖和旧checkpoint兼容机制见workflow。

只用Plus内Codex，不购买额度/充值/升级/额外付费API；限额保存现场结束，不高频重试，不编造重置时间。
平台权限继承及额度恢复后的实际触发仍需真实证据，项目文档不证明后台运行。原生计划由用户管理，不以本文件作为平台配置。
历史启动与交互恢复证据仍在本地.local/development/schedule_state.json及startup_report.md，不上传私人证据。
