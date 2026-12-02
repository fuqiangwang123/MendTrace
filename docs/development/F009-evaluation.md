# F009 冻结任务集与评测

开发中；阶段七F009及唯一队列为范围。先实现协议和指标，再验证8个合成题的标准patch准入、冻结分母、原Agent脚本模式、JSON/CSV重算及单变量对照入口。软件测试、标准patch、已知答案脚本和真实模型效果分别记录，不调用额外付费API，不声称SWE-bench成绩。

## F009.1设计

RunSpec冻结数据/准入/引擎与控制面运行环境、模型模式/脚本、预算、实际镜像、选中分母及特定增强版本hash。compute_metrics始终按预注册ID补齐未执行行，重复/额外ID拒绝；缺usage/费用不补0；空分母率null。classify_failure保留策略、预算、证据、完整性、环境及未执行等原因。

输出既有JSON/CSV派生数据，不取代SQLite任务事实；真实修复成功只能由F008独立Verifier产生。当前仅F009.1开发，不提前标记其他子任务完成。

F009.1实际测试：指标/RunSpec22 passed（0.23秒），覆盖固定分母、全部状态、未知/零值、重复ID、非法数值、受控单变量与API模式不能冒充真实效果；原内核及源码指标回归另行通过。代码/测试质量审查确认只做纯协议与汇总，不调用模型或改任务状态。

## F009.2：八题及标准补丁

包内data/synthetic-v1.json固定4个SYN-D开发题与4个SYN-H公开评估题，含目标失败、已通过回归、原源码、标准源码、MIT来源及逐题/全集规范化SHA；不是秘密盲测或真实仓库benchmark。另有完整合成夹具MIT许可。内容变化即使重算JSON内hash也不能沿用v1固定指纹。

admit_case只在新的应用自有合成目录建立真实当前Git基线，作者明确为fixture@example.invalid测试身份，不伪造开发历史或操作用户目标仓库；复用F002 TextChange四字段写允许源码，复用F008 Verifier执行真实Docker基线与标准patch，SQLite、工件和报告保留。原始合成source字节不变，标准答案不加入Agent上下文，模型调用为0。

实际验收：指标/夹具/序列化共36 passed（0.44秒）；8/8正式题分别reproduced→verified，准入指纹bdaae3609520718560ccf4a8e83850747e833d21673bb9705818f8536ad05470，使用固定镜像sha256:c8696631c49175d4d88fb46e45afb4ac0a02d275008f0ec1a962d015b2733869。真实Commit/Profile与标准patch工件在.local/continuous-batch/F009-formal-admission持久保存，仅本地，不上传Public；未专门采集本轮准入总耗时，不编造性能。完整F009尚未验收。
