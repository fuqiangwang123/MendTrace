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

F009.3设计：冻结后分母及8个源Commit不再变动；读取准入时同时复核原SQLite verified事实、固定Profile及所有真实工件，而非只相信导出的verified文字。为复用F005，增加无导出副作用的ReportBuilder.inspect，和build共享既有动作审计与独立判据；旧v1准入缺少额外导出hash时仍必须通过SQLite/工件再验证，不改原准入文件或重建源Git。

## F009.3：冻结分母与真实证据复核

8个实际标准patch准入完成后，eligible_case_ids与Source Commit/Profile/镜像形成独立固定指纹；运行阶段不能删除失败/阻塞/中断题。load_admission复核数据版本/许可/合成标签/固定镜像、源路径边界、原始报告完整manifest，以及SQLite与所有真实工件。ReportBuilder.inspect与build共享原动作审计及独立判据，返回最小元数据，不重导出、不执行工具或模型。旧v1准入在同样SQLite/工件严格复核下继续可用，未修改已冻结的8个源Commit/分母。

实际测试：指标/数据/原F005证据回归51 passed（31.72秒）；冻结漂移/空合格集/假verified标签11 passed，指定Docker门禁完整13 passed（41.09秒），包含真实gold→分别损坏live stderr与exported patch后拒绝准入。8项既有准入也已直接以SQLite/工件再验证通过，不重复创建题目。

保留失败：初次真实损坏测试在Windows默认深临时目录遇trusted_runner_failed基础设施错误（2 failed/11 passed）；改用项目.local内新建短目录，保留相同镜像/安全参数/断言后全部通过。具体底层路径原因未完全定位，不声称支持任意路径长度；未安装软件或更改系统设置，原失败证据保留。初次回归命令误用不存在的test_report.py，0 tests，纠正实际路径后51项通过，不把未运行算通过。

持续CI兼容：Docker验收状态是可变验收元数据，receipt仅走工程门禁；任何源码/依赖/队列契约修改仍全矩阵。真实inline selector在独立Git夹具验证metadata=false、dependency=true、中文source=true。并显式UTF-8/NUL读取Git输出，修复Windows默认编码导致无意义全量触发与非ASCII路径误分类。未关闭任何实际测试、未修改桌面Automation；旧F003记录CI的3个macOS容量取消已核实无执行步骤并仅重跑未成功项，正式源码80ae544已有16项成功。

F009.4设计：逐题复用原TaskController/Agent；运行开始即落全体选中行，任务前标unknown/in_progress，任务后原子保存，取消保留其余not_run；初始分母、预算/模型/源码/环境hash冻结。默认仅已知答案脚本，API产品路径必须显式授权和预算/价格/批准计划；本次开发不执行任何付费API。单题/全集都要求新输出目录，原source不改，输出失败/阻塞/unknown不能被遗漏。

F009.4实际恢复验证：41软件单测、独立候选53 passed/2 skipped，真实固定镜像下8题已知答案脚本全部verified，16请求/24动作，Token/价格缺失保持null。所有报告重新复核一致；软件测试和脚本协议结果分开，不宣称真实模型修复率。正常取消保留not_run，普通试验异常只暴露安全异常类型，不把失败行丢出分母。


F009.5命令：`mendtrace eval run --admission <已冻结准入.json> --output <新目录> --model scripted [--case SYN-D01]`；`mendtrace eval summary <已有结果目录>`只读重算JSON/CSV及逐题报告。summary.json可重新派生，不能覆盖真实结果；删除行/改变选择/CSV漂移拒绝，缺独立报告的verified降为unknown。成功/未全成功/输入错误退出码分别0/1/2。CLI没有付费模型入口，不要求API Key。

F009.6入口：`mendtrace eval compare <baseline目录> <enhanced目录>`。先分别重算证据，再要求同一有序分母和其他全部RunSpec字段，仅比较none到一个增强，输出缺证据问题、差值和已知答案合成局限。当前未执行P1效果实验；实际增强provider在F010—F012实现后接入，不能凭修改结果标签冒充收益。


## 架构、调用链和数据流

控制面顺序为load_frozen_dataset→load_admission（重新检查SQLite与工件）→EvaluationRunner.run→run_case→BudgetManager/BudgetedModelClient→原TaskController/Agent→受控Docker工具→全新Verifier→ReportBuilder→逐题JSON/CSV→summarize_run/compare_outputs。
独立验证而不是模型文字决定verified；标准答案脚本只测试工程链路。SQLite仍是单题动作/预算/验证真源，评测JSON是冻结运行及导出索引，不替代任务数据库。

RunSpec冻结数据、准入、引擎文件及Python/平台、脚本、预算、镜像、选中分母和增强版本。run.json先保存身份，再保存全体pending行；每题开始为unknown/in_progress，结束原子写结果；崩溃不盲目重放。普通异常保留安全类型，不保存异常payload。取消保留未执行题为not_run，分母不缩小。输出目录必须新建且位于源仓库之外。

Operation/工具失败、LLM请求数、已测usage及独立报告hash逐题保留。没有Token/价格数据时JSON null、CSV空字段，不能补0。results.csv必须和原JSON重算相同；summary.json属于可重建缓存，读取时不作为成功真源。报告缺失或被改写会把原verified降为unknown并列出evidence_issues。

## 故障集与局限

六类故障与八题修复分母分开：permission_denial对应test_real_fake_success_approval_and_budget_cannot_be_bypassed；timeout对应test_real_timeout_stops_child_processes；cancellation对应test_real_persistent_cancel_closes_owned_container；crash_before_result对应test_real_unknown_write_is_preserved_and_never_replayed；asset_tampering对应test_tampered_or_missing_assets_never_pass；environment_blocked对应test_resume_cli_missing_docker_is_structured_and_never_falls_back。实际运行状态另记进度及JUnit，不把名称映射当作已通过。
Docker CI加入test_eval_admission和单题test_eval_runner，实际复现→标准patch准入→原Agent脚本修复→独立报告→损坏报告降级；不依赖开发机已有准入工件，不启用付费模型。软件回归默认未启用的Docker用例必须在指定Docker门禁另验，不能将skip计为通过。
公开8题不是秘密盲测或真实仓库benchmark；脚本含已知答案。P1增强入口仅作受控单变量比较，未实测收益；产品API factory草稿尚未纳入本功能提交或调用。本轮CLI明确只支持scripted。

## Python与面试问答

1. 为什么不用成功样例数作分母？执行前冻结的选中合格ID才是分母，运行后遇环境失败、取消和unknown也必须保留。
2. frozen dataclass能保证所有数据不可变吗？RunSpec仅含标量hash，冻结字段有效；嵌套结果仍需复制、原子写并验证，不把注解当权限控制。
3. 为什么脚本8/8不等于模型修复率？脚本直接给已知标准答案，只验原Agent/策略/容器/Verifier及证据链，不评估自主推理。
4. JSON和CSV如何一致？CSV只投影声明的数字/状态字段，缺失留空；两边compute_metrics按相同ID重算并比较，未知usage不默认0。
5. 如何公平比较Skills/Map/Memory？先验证两份原报告，再固定版本、数据、准入、引擎、模型/脚本、预算、镜像和分母，只改变一个增强及其hash；没有实测就不写提升。

调试可在EvaluationRunner.run逐题原子写前、TaskController.run、Verifier.verify_candidate、summarize_run证据重算处设断点；先用CLI summary只读体验，再在可信合成源和固定Docker镜像上运行单题。练习：复制结果目录并删除一份report/patch.diff，验证summary降为unknown且分母保持不变；不要改原始验收工件。

集中验收本轮实际结果：软件全量1283 passed/62 skipped/1 deselected（短私有临时目录；原17项路径深度失败保留）；独立故障/准入损坏15 passed；新Docker评测smoke1 passed；8题已知答案脚本8/8且报告复核一致。六类故障中的crash_before_result复核已落SQLite意图但未确认结果的恢复边界，不宣称模拟了宿主断电。构建/分发及101源码一致安装wheel、43资源测试通过；尚须等待正式Push的精确SHA远端CI。
