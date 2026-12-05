# 贡献者源码阅读路线

普通使用先读[使用路线](USAGE.md)。此处面向维护者，不要求使用者执行 L01–L12，不记录个人掌握程度或求职计划。

1. cli.py → config.py：区分 chat/task 与配置授权。
2. tasks/spec.py → repository/git.py → tasks/store.py：输入冻结为 hash，建立独立工作区，持久化身份和状态。
3. agent.py → models/client.py → runtime/budget.py：请求、摘要和重试共享预算，模型只提出候选行动。
4. runtime/validation.py → policy → runtime/dispatcher.py：参数校验先于执行，策略和精确审批决定权限。
5. execution/docker.py → verification/verifier.py：隔离执行与独立重建测试分工，不能用模型回复替代验证。
6. evidence → evaluation：关联事件、脱敏工件和报告，固定准入/输入/分母，证据不全不能算成功。
7. skills → indexing → memory → contextual/assembly.py：来源和 hash 核验后占有限上下文，知识不授予权限。

可选练习：选一个已有测试画出输入、调用路径和输出，再解释一个拒绝用例为什么不执行。需要运行时再参考[开发者案例](04-HANDS-ON-LABS.md)。

十二模块与 74 子任务见[实现索引](../development/task_index.md)，可重复检查及边界见[工程验证](../audit/TEST_VERIFICATION.md)。
