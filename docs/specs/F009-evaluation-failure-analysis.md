# F009 冻结任务集、评测与失败分析

状态：阶段七设计已本地实现并集中验证；远端验收状态以唯一队列为准。优先级：P0。旧编号：F09。前置依赖：F005、F006、F008。

## 1. 功能编号及名称

F009。定义冻结输入、逐任务证据、修复和失败口径，建立P0基线与P1对照依据。

## 2. 功能需求

分开软件测试/脚本模型/真实模型、合成/真实仓库；先定准入和分母再跑；保留失败/阻塞/停止/取消/unknown；可从原结果重算汇总。


### 已批准的增量要求（2026-11-30）

补充PACK-F01/F02/F06/F11：保留原4+4题及独立故障集；同夹具反复判定一致；单题/全集/新输出目录及退出码明确；JSON逐题结果可重算，耗时/步骤/工具失败/usage缺失如实标记。先冻结现有软件基线，不前移领域runner开发；公平对照控制版本/模型/预算；已实现后接低成本CI smoke，不冒称SWE-bench。

公共开发、Git和安全要求见 [workflow](../development/workflow.md)；逐条来源见 [需求映射](../development/requirement_mapping.md)。原第20–24节与上述补充均是验收要求；实现状态以任务索引和当前代码为准。

## 3. 实际工程问题

避免把508个单测写成修复率、只展示成功样例、运行后删困难任务，以及把人工标准补丁收益算成模型效果。

## 4. 用户使用场景

比较无增强与Skills/Map/Memory模式，在相同输入/预算下查看每题结果、工具错误、成本未知项和具体失败原因。

## 5. 原项目已有实现

`历史本地证据（未随公开工程分发）`和examples；历史证据在 `历史本地证据（未随公开工程分发）`。它们是实现正确性与最小真实读取，不是领域修复benchmark。

## 6. 当前实现不足

没有预注册任务集、独立验证计分或统一失败分类；无真实修复率，不能复用作者或参考项目数字。

## 7. 参考项目及具体源码

[mini swebench.py](https://github.com/SWE-agent/mini-swe-agent/blob/04d809ceab9df28f9adaed044884180159172930/src/minisweagent/run/benchmarks/swebench.py)：process_instance/update_preds_file；[Trae run_evaluation.py](https://github.com/bytedance/trae-agent/blob/e839e559ac61bdd0e057c375dd1dee391fee797d/evaluation/run_evaluation.py)：BenchmarkEvaluation，MIT。参考逐实例/提交与评分分离，不下载全量SWE-bench。

## 8. 技术选型及替代方案

标准库JSON/CSV+既有Verifier，无新统计平台；替代完整外部benchmark和模型评分。先用人工构造小题验证工程协议，再准入真实题。

## 9. 推荐方案与理由

4开发+4固定评估合成任务，先人工标准patch证明题有效，再脚本模型，真实模型独立显式付费实验。公开评估集不声称秘密盲测，记录公开性与污染风险。

## 10. 新增文件

未来 `../../mendtrace/evaluation/dataset.py`、runner.py、metrics.py、failures.py；tests/fixtures/repair_tasks冻结manifest/仓库夹具/可信验证资产；tests/unit/test_eval_metrics.py、tests/integration/test_eval_runner.py。

## 11. 修改原有文件

未来repair_cli增加eval run/summary；evidence报告引用逐题结果；F008提供固定verdict。原始复现报告和旧评测文件不覆盖。

## 12. 核心类、函数及接口

load_frozen_dataset(manifest)->Dataset；admit_tasks(dataset)->AdmissionReport；EvaluationRunner.run(run_spec)；compute_metrics(task_results,frozen_denominator)；classify_failure(result)。命令默认scripted，真实调用需显式配置。

## 13. 主要数据结构

Dataset记录id/version/source/license/split/task hash/Commit/Profile；RunSpec记录模型/参数/预算/镜像/增强开关/数据hash；TaskEvaluation引用task_id、verdict、测试、工具、usage/时间/费用与失败类别。故障夹具分独立集合不混修复分母。

## 14. 完整调用流程

冻结任务→准入复现→冻结合格子集/分母→标准patch检查→运行声明的模型模式→独立验证→逐题输出→重算总体分布和合格子集verified率→失败工件索引。运行中新增阻塞保留，不事后踢出分母。

## 15. 与原模块关系

不改Loop为评测循环；runner逐任务调用Controller；Tools正确性按动作分类，LLM usage按尝试汇总，Context消融使用相同固定任务与预算。

## 16. 新功能依赖

F005证据、F006预算、F008独立判定。F010—F012效果比较在此后，不阻止其纯单测先做；真实仓库数据是后续准入，不是默认已拥有。

## 17. 实现步骤及独立子任务

F009.1协议/指标；.2合成题及标准补丁；.3准入/分母冻结；.4runner；.5汇总重算/失败分类；.6P1消融入口。任务：SYN-D01运算符、D02分块尾块、D03布尔解析、D04闭区间；SYN-H01 clamp、H02零权重均值、H03负索引、H04末尾后缀。每题有目标失败和已通过回归。

## 18. 异常与边界

空分母为null而非100%；缺证据unknown；缺失usage/价格不补0。重复任务ID/版本冲突拒绝。故障夹具覆盖拒绝、超时、取消、崩溃、篡改、环境阻塞，单独报通过情况。

## 19. 权限与安全

真实评测需用户预算；合成标准patch不放Agent上下文；来源/许可记录，真实题不自动下载私有代码或传播日志。task描述不能覆盖可信验证Profile。

## 20. 单元测试

分母固定、空集合、重复ID、各终态、缺费用/usage、从CSV/JSON重算一致、失败分类不吞策略问题。

## 21. 集成测试

标准patch全部预期通过、故意错patch被拒；脚本模式完整跑集并导出；部分执行中断仍保留全部任务状态与分母。

## 22. 回归测试

固定任务hash变化必须显式升级数据版本；无增强基线保留；软件单测结果与修复指标始终分开。

## 23. 手动体验

实现后 `mendtrace eval run --dataset <冻结清单> --model scripted --output <新目录>`；`mendtrace eval summary <结果目录>`重算。真实模型/仓库未执行前报告标未测。

## 24. 可执行验收标准

- F009-A1：8合成题和故障集来源/版本/hash/标准patch准入可复核。
- F009-A2：指标可从逐题结果重算，分母不因运行失败改变。
- F009-A3：脚本/真实、合成/真实仓库清晰标记，未知不变0。
- F009-A4：未实测不宣称提升，P1对照固定输入/模型/预算及单变量。

## 25. 重要技术知识

评测协议、数据污染、分母偏差、可重复实验、消融和失败分析。

## 26. 设计取舍与解释

能说明软件测试与Agent效果评测区别，成功率如何定义，如何避免选择性报告以及为什么小型合成题只证明工程链路。
