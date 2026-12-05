# F008 受控修复编排与独立验证

状态：实现及完整功能验收已通过；实际源码、测试及CI证据见 docs/development/F008-verification.md 和唯一任务队列。优先级：P0。旧编号：F08。前置依赖：F002、F003、F004、F005、F006、F007。

## 1. 功能编号及名称

F008。复用Agent内核，将任务准入、基线复现、候选修复、独立验证和停止形成业务闭环。

## 2. 功能需求

只有独立Verifier可提交verified；固定测试/runner/config不能被Agent修改；候选补丁从新基线重建验证；失败可有界反馈再修。


### 已批准的增量要求（2026-11-30）

补充PACK-F05/F07/F09/F11：可配置轮数/调用次数/任务超时、取消及重复失败保护；有限反馈修复，基础设施故障不反复改代码；终止原因与事件一致。原同步Loop保留，写操作串行；恢复不能重放未知副作用。负向夹具含用户并发修改、错误patch、测试篡改及假成功话术。

公共开发、Git和安全要求见 [workflow](../development/workflow.md)；逐条来源见 [需求映射](../development/requirement_mapping.md)。原第20–24节与上述补充均是验收要求；实现状态以任务索引和当前代码为准。

## 3. 实际工程问题

模型可以通过改测试、跳过测试或完成话术制造表面成功；同一候选目录测试可能被缓存/配置污染。退出码0不充分。

## 4. 用户使用场景

复现calculator失败，Agent只改允许源码，独立环境通过目标和既有回归；若只删测试或改预期则明确失败而非完成。

## 5. 原项目已有实现

`../../mendtrace/agent.py`模型观察工具结果后继续循环；tools/edit.py/bash.py可改测；examples演示多为脚本模型。

## 6. 当前实现不足

无强制基线、固定验证资产、独立运行器与最终状态；模型停止即返回文本，无业务级修复判据。

## 7. 参考项目及具体源码

[mini DefaultAgent](https://github.com/SWE-agent/mini-swe-agent/blob/04d809ceab9df28f9adaed044884180159172930/src/minisweagent/agents/default.py)模型/环境边界；[Trae BenchmarkEvaluation](https://github.com/bytedance/trae-agent/blob/e839e559ac61bdd0e057c375dd1dee391fee797d/evaluation/run_evaluation.py)独立容器评测，MIT。借鉴提交与评分分离，不搬完整SWE基础设施。

## 8. 技术选型及替代方案

Python TaskController+独立pytest runner/JUnit；替代完全依赖模型自评或在原目录直接跑pytest。第一版限可复现Python任务，不重写Loop或引入LangGraph。

## 9. 推荐方案与理由

基线/验证使用同一固定镜像/Profile。冻结case IDs、测试/config/runner hash，关闭不必要插件发现；可信runner在候选路径加入前加载必要组件。新环境只接允许patch，不沿用候选缓存/临时文件。

## 10. 新增文件

未来 `../../mendtrace/tasks/controller.py`；verification/contracts.py、runner.py、integrity.py、junit.py；tests/unit/test_verdict.py、tests/integration/test_repair_workflow.py。

## 11. 修改原有文件

未来repair_cli接task run/resume；Agent增加生命周期/事实注入/受控dispatcher接入；storage/lifecycle注册验证迁移；evidence导出patch与验证。不改原参考仓库。

## 12. 核心类、函数及接口

TaskController.run/resume；Verifier.run_baseline/verify_patch；IntegrityChecker.check_assets/check_patch；parse_junit；VerificationResult。Controller调用原Agent.chat，负责候选/验证/停止，不实现另一个推理Loop。

## 13. 主要数据结构

VerificationProfile：测试资产hash、runner/config hash、固定case IDs、基线目标失败/回归通过期望、镜像摘要/超时；VerificationResult含commit/patch/profile/image、逐测试outcome、计数、完整性、exit_code/工件/verdict/reason。

## 14. 完整调用流程

准入→冻结资产→新基线测试→确认预期失败及原通过项→Agent定位/编辑→patch范围/hash检查→新验证副本仅应用patch→可信runner→校验完整性/测试集合→通过verified；失败且预算允许反馈Agent，否则failed/stopped/blocked并导出。

## 15. 与原模块关系

Agent生成候选不判成功；Tools受F004/F007；LLM/摘要受F006；Context注入上次可信反馈；Session记录对话，Verifier不读取模型话术作为裁判。

## 16. 新功能依赖

F002—F007全部集成验收是前置；F001经传递依赖。F009消费结果，F012可引用已验证任务。Docker不可用不能宣称本功能受控闭环通过。

## 17. 实现步骤及独立子任务

F008.1 Profile和verdict矩阵；.2基线复现；.3资产冻结；.4patch重建；.5runner/JUnit；.6Controller反馈循环；.7取消/崩溃集成；.8负向验证。先使用已知标准补丁证明验证器有效，再接脚本Agent。

## 18. 异常与边界

基线全通过/缺依赖/不复现→blocked；无测试、集合变化、skip/xfail异常、资产hash变化、回归失败、超时/不完整工件均不可verified。可修复失败限预算回圈；测试基础设施错误不当成模型代码错误反复改。

## 19. 权限与安全

Agent不能改测试/runner/config/镜像或写任务成功状态；补丁应用前逐路径检查，防patch穿越。验证容器仍无凭据/网络。明确Python候选实现可能干扰进程，不宣称任意恶意代码绝对可信。

## 20. 单元测试

verdict全组合：目标修复/回归/零收集/skip/xfail/集合变化/hash变化/坏JUnit/退出码不一致；patch越界/新增文件/空patch。

## 21. 集成测试

真实工具+脚本模型+Docker：失败→允许源码补丁→独立通过；一轮失败后第二候选；途中取消、预算耗尽与验证器错误。检查源目录和测试hash不变。

## 22. 回归测试

原Agent消息配对、Tool/LLM/Context测试保持；故意删测试/改预期/伪造成功输出不可verified；同标准补丁反复验证结果一致。

## 23. 手动体验

实现后 `mendtrace demo repair --case SYN-D01 --scripted`（需要真实Docker），再task export核对失败基线/patch/独立测试；有预算才另用task run --allow-api。以上命令尚未实现。

## 24. 可执行验收标准

- F008-A1：模型说完成不能设置verified，只有Verifier判定可完成。
- F008-A2：基线复现失败、零收集/篡改/回归失败均不通过。
- F008-A3：新环境仅基线+允许patch，固定测试/hash/镜像可追溯。
- F008-A4：成功和失败均可导出证据，反馈回圈和取消有界，原目录不变。

## 25. 重要技术知识

业务编排、oracle、验证污染、独立环境、JUnit、回归与停止条件。

## 26. 设计取舍与解释

能回答为什么“pytest退出0”仍可能是假成功，如何证明补丁相对于固定基线的效果，以及Agent为何不能自行验收。
