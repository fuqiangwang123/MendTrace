---
name: agent-evaluation
description: Verify implemented MendTrace behavior through offline software tests or explicitly authorized agent evaluations, distinguishing fake-model checks from real model evidence.
---

# agent-evaluation

先核对实现、对应规格、环境、数据来源及预算；功能未实现不生成评测成绩。沿用 scripts/verify.py 与 pytest，区分单元/集成/回归、脚本模型、真实模型、合成任务和真实仓库。
软件测试检查确定性契约；Agent Evaluation 需要冻结输入、版本、规则、预算、分母及失败分类。仅在实际可测时记录任务完成/工具正确/验证通过、Token、耗时和对照。未知 usage/费用不记零。默认不调用真实付费 API；已授权也只执行限定请求与预算。保存脱敏工件及精确命令，报告失败/跳过/未测边界，更新 PROGRESS，不虚构指标。

需求来源与验收使用docs/development/requirement_mapping.md和正式规格；状态只更新task_index的queue。固定GPT-6.1 Sol，真实模型/预算和Codex平台额度分开。测试产物留.local；Git收尾由已授权开发流程按workflow完成，本评测Skill不自行扩权。
