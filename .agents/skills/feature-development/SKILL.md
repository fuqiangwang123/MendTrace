---
name: feature-development
description: Develop one explicitly authorized MendTrace feature from its confirmed specification, with implementation, regression verification and teaching; do not start another feature.
---

# feature-development

读取 AGENTS.md → PROGRESS.md → PLANS.md → 当前 docs/specs/ → 相关源码与测试，检查 Git 状态及已有改动。明确当前功能编号、验收条件和授权；常规设计自行保存并执行；重大安全或架构冲突才暂停。
按 docs/development/workflow.md 制定最小实施步骤；确定性逻辑适用 TDD，保留有效上游断言。只实现当前功能，默认离线验证，记录精确命令和失败/跳过原因。完成后检查 Diff、解释输入输出/调用链/取舍/Python/断点/体验，更新 PROGRESS 和必要 ADR。仅完成已授权子任务，不进入下一功能。合格成果依workflow持续授权真实commit并普通push已核验Public远端develop；不自动merge main，不强推。queue是唯一任务状态，关键步骤保存checkpoint；固定GPT-6.1 Sol及真实核验强度。
