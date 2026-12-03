# ADR 0002-loop-and-control-plane: 保留同步 Loop 与控制面边界

状态：已确认的历史设计决定；正文的未来/未实现指设计时点，当前实现与验收以唯一任务队列、PROGRESS.md 和 docs/audit 为准。

## 背景

目标是修复执行可靠性，不重新开发推理框架。

## 候选

自有同步 Loop、大型编排框架、长期包装双运行时。

## 决定

保留 Agent/LLM/Tools/Context；未来 TaskController、Dispatcher、Verifier 分职责。

## 优缺点与影响

变更集中且可解释；代价是需自己维护控制契约。目标模块尚未实现。

## 证据与复审条件

来自阶段七总方案、功能规格和本轮用户确认。现有 Loop 无法满足有证据的业务约束时评审。
