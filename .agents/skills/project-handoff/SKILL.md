---
name: project-handoff
description: Restore or prepare minimal cross-chat MendTrace context from actual progress, specification, Git status, test evidence and recent decisions; do not depend on full chat history.
---

# project-handoff

读取 AGENTS.md、PROGRESS.md、PLANS.md、当前规格与最近相关 ADR，检查 Git status/diff 和本地测试证据的时间/命令。按需补读 .local/handoff/，不无差别读取全部历史。
更新真实进度；输出项目版本/分支/基准、已完成/已验证/未开始、未提交修改、当前子任务、规格与验收、最近测试、问题、决定、授权范围及下一步。没有新运行不能复用历史结果冒充本轮结果。交接保存 .local/handoff/，公共 PROGRESS 不含个人绝对路径或密钥。先读task_index的权威queue和workflow；恢复Git提交/备份/CI状态但不凭交接启动业务。固定GPT-6.1 Sol；保存实际强度或UNVERIFIED。交接整理本身不触发发布；已授权开发任务的按三级workflow记录子任务本地Commit/LOCAL_COMPLETED、完整功能集中验收及Push/CI、全部功能最终验收，默认不逐子任务全量回归或Push；本地完成与功能远端完成分开，恢复须带feature_acceptance；保留旧checkpoint，不需重复询问，不自动merge main。
