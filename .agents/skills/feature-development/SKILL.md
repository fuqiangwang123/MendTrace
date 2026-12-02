---
name: feature-development
description: Develop one explicitly authorized MendTrace feature from its confirmed specification, with implementation, regression verification and teaching; continuous runs may select the next authorized feature after its dependency and remote acceptance gates pass.
---

# feature-development

读取 AGENTS.md → PROGRESS.md → PLANS.md → 当前 docs/specs/ → 相关源码与测试，检查 Git 状态及已有改动。明确当前功能编号、验收条件和授权；常规设计自行保存并执行；重大安全或架构冲突才暂停。
按 docs/development/workflow.md 制定最小实施步骤；确定性逻辑适用 TDD，保留有效上游断言。每个工作单元限定当前功能范围，默认离线验证，记录精确命令和失败/跳过原因。完成后检查 Diff、解释输入输出/调用链/取舍/Python/断点/体验，更新 PROGRESS 和必要 ADR。每单元仅实施已授权范围；连续运行完成当前单元后按workflow重新选择依赖就绪单元，跨功能必须先通过相应远端验收门禁，不以完成单个子任务或功能为默认停止点。依workflow三级机制：子任务局部单测/必要集成、自审/安全、修复重测、进度/checkpoint后本地Commit，默认不全量回归/Push，高风险扩大测试；完整功能集中验收/全量回归/适用评测与SQLite、Docker验证/完整审查和中文学习文档后普通Push已核验Public develop并验CI，CI未通过功能不COMPLETED；全部功能后最终系统验收；不自动merge main，不强推。queue是唯一任务状态，关键步骤保存checkpoint；固定GPT-6.1 Sol及真实核验强度。
