# F005 持久事件、审计、工件与报告

状态：完整功能验收通过，远端 CI 46802942755 全15项成功；唯一队列门禁COMPLETED。优先级：P0。旧编号：F06。前置依赖：F001、F003、F004。实际实现与证据见 [学习/验收记录](../development/F005-evidence.md)。

## 1. 功能编号及名称

F005。用可追溯事件和有界工件保存任务证据，导出JSON/Markdown/patch。

## 2. 功能需求

记录动作何时开始、是否获批、如何结束、结果在哪里；大输出流式落盘，区别预览截断和捕获不完整；失败也可导出。


### 已批准的增量要求（2026-11-30）

补充PACK-F02：事件版本、task/run/session/action/tool关联、耗时、可选父ID；run/model/tool/denied/cancelled/checkpoint事件映射现有语义。SQLite真源，JSONL仅导出；查询按ID/序列定位，损坏末行/超长payload/磁盘失败须明确，不吞主错误；必要审计失败阻止新副作用。不记录私密推理。

公共开发、Git和安全要求见 [workflow](../development/workflow.md)；逐条来源见 [需求映射](../development/requirement_mapping.md)。原第20–24节与上述补充均是验收要求；实现状态以任务索引和当前代码为准。

## 3. 实际工程问题

终端滚屏不能支持复核；无界capture_output会耗内存；只截展示会丢证据或产生“日志看起来成功”的误判。

## 4. 用户使用场景

测试输出巨大或命令超时后，用户仍可定位完整已捕获输出、截断原因、补丁hash和可信验证关联。

## 5. 原项目已有实现

`../../mendtrace/cli.py`回调展示；tools/bash.py先捕获再展示截断；tools/edit.py局部diff；hooks.py外部观察。

## 6. 当前实现不足

无统一task/action/event关联；大输出可能先全进内存；消息摘要不是完整审计；无必要证据完整性判定。

## 7. 参考项目及具体源码

[OH stream_events.py](https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/engine/stream_events.py)类型化事件；[Trae TrajectoryRecorder](https://github.com/bytedance/trae-agent/blob/e839e559ac61bdd0e057c375dd1dee391fee797d/trae_agent/utils/trajectory_recorder.py)，均MIT。借鉴关联记录，不复制无界完整消息保存。

## 8. 技术选型及替代方案

SQLite事件索引+文件工件+Markdown/JSON导出；替代全量JSONL真源或监控平台。SQLite与动作同事务，JSONL仅导出，避免双真源。

## 9. 推荐方案与理由

关键事件随状态事务写入；工件临时文件流式写、hash后原子落位并登记。崩溃孤儿文件可检查，不把缺文件登记成有效证据。

## 10. 新增文件

未来 `../../mendtrace/evidence/events.py`、artifacts.py、redaction.py、report.py；tests/unit/test_artifacts.py、tests/integration/test_evidence_capture.py。

## 11. 修改原有文件

未来storage迁移增events/artifacts；dispatcher/lifecycle和后续backend接EventSink；CLI渲染订阅结果，不能把打印当状态提交。原报告脚本不覆盖。

## 12. 核心类、函数及接口

EventSink.emit(event)；ArtifactStore.capture(stream,limits)->ArtifactRef；ArtifactStore.verify(ref)；ReportBuilder.build(task_id)->ReportBundle。任务导出显式output，已存在文件默认拒绝覆盖。

## 13. 主要数据结构

Event(task_id,sequence,action_id,type,at,payload)；ArtifactRef(id,relative_path,sha256,media_type,bytes,complete)；ReportBundle包含result.json/report.md/patch/测试工件清单。无patch时明确原因，不伪造空成功补丁。

## 14. 完整调用流程

动作意图+事件事务→输出分块脱敏/捕获→记录完整性/hash→动作结果+结束事件事务→报告从DB和验证工件构造。导出可重复，不重新跑模型。

## 15. 与原模块关系

保留on_token/on_tool即时体验；不以回调出现证明执行。Context只引用预览和工件ID，LLM不修改审计。原Session继续保存聊天，不变成事件库。

## 16. 新功能依赖

F001结果、F003事务、F004决策。F006记录模型尝试，F007接进程流，F008输出可信验证，F009消费逐任务证据。

## 17. 实现步骤及独立子任务

F005.1事件类型/顺序；.2工件落位/hash；.3有界捕获/脱敏；.4动作事件一致性；.5报告导出；.6故障/超量测试。流式捕获必须排空stderr/stdout防死锁。

## 18. 异常与边界

初值每动作捕获10MiB、预览16KiB、任务工件100MiB，可信配置可调。超限继续排空管道但标记incomplete；必要验证工件不完整不能成功。磁盘满、hash不符、缺文件、导出路径冲突明确报错。

## 19. 权限与安全

配置字段和已知凭据值脱敏，跨分块匹配也应覆盖；不保存完整环境/配置repr。reasoning全文默认不持久化。源码/日志也可能敏感，默认只本地，不自动上传。

## 20. 单元测试

事件顺序、工件路径穿越拒绝、hash不符、预览与捕获分离、跨分块密钥脱敏、额度边界和原子落位失败。

## 21. 集成测试

进程同时大量stdout/stderr，超时后证据存在；DB提交失败/磁盘满；报告的动作数和DB一致，不能由模型成功文本覆盖verdict。

## 22. 回归测试

原CLI流式和Session不丢消息；已有学习/复现工件不被覆盖；多次导出内容一致（允许明确的生成时间差异）。

## 23. 手动体验

实现后运行成功/失败临时任务，`mendtrace task export <task-id> --output <新目录>`；人工核对patch hash、错误事件、测试工件和截断标记。

## 24. 可执行验收标准

- F005-A1：每动作有开始/结果关联，关键事件与状态一致。
- F005-A2：大输出不全量驻留内存，限额和不完整标记有效。
- F005-A3：导出可追溯固定输入、patch和验证证据，未知保持未知。
- F005-A4：秘密夹具不出现在日志/报告；旧工件不覆盖。

## 25. 重要技术知识

流处理、背压、原子文件、哈希、脱敏、状态/事件一致性和证据链。

## 26. 设计取舍与解释

解释为什么截断终端输出没有解决内存问题，以及日志、审计和业务事实为何要分清真源。
