---
name: project-code-review
description: Perform a read-only review of MendTrace changes against the relevant specification, focusing on correctness, permission boundaries and regressions; an authorized development workflow may fix findings after this read-only review.
---

# project-code-review

读取 AGENTS.md、当前规格、git status/diff、相关源码和测试，核对实际实现，不相信提交说明的完成声明。重点检查正确性、架构一致性、权限绕过、路径边界、异常/并发/取消、测试缺失、回归、无关复杂度与规格偏离。
只输出可操作的问题，按严重程度排序；每项提供严重程度、实际源码路径、准确行号、触发条件、原因和修复建议。没有问题时说明检查范围及未验证部分，不能宣称绝对安全。默认不改代码、不提交、不推送。

自动开发已获持续授权：执行专门代码与测试质量审查轮次，记录缺陷/修复/重测；不要求用户另开审查聊天。审查本身只读，修复由已授权开发流程继续。
