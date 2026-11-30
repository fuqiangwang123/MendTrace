---
name: project-handoff
description: Restore or prepare minimal cross-chat MendTrace context from actual progress, specification, Git status, test evidence and recent decisions; do not depend on full chat history.
---

# project-handoff

读取 AGENTS.md、PROGRESS.md、PLANS.md、当前规格与最近相关 ADR，检查 Git status/diff 和本地测试证据的时间/命令。按需补读 .local/handoff/，不无差别读取全部历史。
更新真实进度；输出项目版本/分支/基准、已完成/已验证/未开始、未提交修改、当前子任务、规格与验收、最近测试、问题、决定、授权范围及下一步。没有新运行不能复用历史结果冒充本轮结果。交接保存 .local/handoff/，公共 PROGRESS 不含个人绝对路径或密钥。停止于用户授权边界，不自动进入下一功能或执行 Git 发布。
