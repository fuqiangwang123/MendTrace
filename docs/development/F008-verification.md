# F008 受控修复与独立验证

## 实施设计与分阶段实现

沿用同步Agent.chat，TaskController负责准入、失败基线、有限修复反馈和终止；没有第二个推理Loop。SQLite为唯一任务与验证事实源，模型文本不能写verified。前置F007完整远端门禁通过后实施，F003.6依赖本功能的恢复收尾不提前完成。

依唯一队列：.1严格VerificationProfile/VerificationResult/verdict矩阵；.2同一固定镜像失败基线；.3测试/config/runner及case IDs冻结；.4仅允许patch的新环境重建；.5可信pytest runner/JUnit；.6Controller与原Agent/预算客户端；.7取消/故障恢复；.8错误补丁/零收集/skip/集合变化/资产篡改/假完成话术负向验收。每子任务本地提交；完整功能全量回归、Docker/SQLite/评测/中文学习后Push与CI。

独立验证环境从F002冻结Git对象重新建立，不复用候选缓存、临时文件、用户配置或原仓库当前工作区；仅应用已校验路径/hash的patch。测试及配置只读，可信runner在候选路径加入前加载pytest，禁插件自动发现，固定测试ID集合。逐项检查目标失败/原通过项、测试资产/runner/config hash、JUnit完整性、实际退出码、工件完整性与取消CAS。零测试、skip/xfail、重复/变化的集合、坏XML、超时和缺证据不能verified；Python恶意实现能干扰同容器测试进程的限制必须明确，不宣称绝对oracle。

Verifier专用执行能力与Agent工具分开；共享同一真实DockerBackend实现，验证backend不可注册进Agent dispatcher。验证动作独立关联任务/action/resource/profile/patch/image；结果和最终状态在SQLite事务中CAS提交，取消或用户并发修改先赢时不得标verified。恢复先观察资源，不重放未知副作用。

先用标准补丁与错补丁验证验证器，再接脚本Agent；所有开发测试默认离线，本地Docker不调用付费模型。完整记录各阶段真实失败，不删测试或降低断言。


F008.1当前设计/实现：不可变VerificationAsset/Profile/TestOutcome与纯judge_verdict，不接受模型完成文本。固定case IDs/预期基线失败/资产/镜像/runner/config hash共同冻结；所有目标通过且退出0、集合一致且证据完整才返回verified候选判定，真正任务状态仍需后续Verifier事务写入。基线必须精确复现预期失败，其余原通过项不能回归；skip/xfail/xpass/error/集合变化/缺工件/错误身份/空patch/退出码不符均拒绝。取消优先。

验证命令不允许Profile登记自定义argv：后续Verifier通过同一个DockerBackend的verification专用能力运行固定可信模块；冻结Profile JSON以独立只读文件挂载到镜像固定控制槽，不用命令行嵌套Profile JSON、不给Agent改命令或配置的入口。验证backend不能装配进Agent Dispatcher。容器中候选、配置与Profile只读，结果走有限结构化输出和原工件通道。

TDD首轮因为尚无verification模块而真实collection error；实现后26项矩阵测试通过。专门审查补充非法集合元素、禁止自定义验证命令、整体Profile字节上限；修正后重测再本地提交，不提前标完整功能完成。

F008.1修正后39项矩阵/Profile测试通过并本地提交7dba2f7。F008.2设计：复用F002导入算法，从已核验缓存Git对象新建基线环境，不依赖原仓库当前状态；SQLite v6新增冻结验证Profile与逐次验证事实，历史DDL不改。为实际基线复现实现可信pytest模块的最小完整链路，同一真实DockerBackend提供专用verifying动作与只读Profile挂载；后续.3/.4/.5扩充资产/patch/JUnit负向验收，不用Fake基线冒充Docker。


F008.2当前实现：F002导入流程抽出共享_import_snapshot，新增prepare_frozen_workspace从已核验cache.git克隆，原仓库/canonical候选变化都不进入新基线。SQLite迁移v6只新增verification_profiles与verifications两表；验证意图只允许verifying状态及已冻结Profile，Agent普通动作仍只允许running。DockerBackend保持唯一实现，验证能力只能运行固定runner，Profile单文件只读挂载、非root可读模式只设于新建控制副本；验证backend禁止装进Agent dispatcher。

可信runner先导入pytest，再加入/workspace，固定config/禁自动插件和conftest，固定文件收集；Hook写精确case ID与逐项结果，JUnit核对集合/计数/状态，不信stdout成功话术。日志/JUnit/Frame均有界，实际pytest退出码与容器程序退出分开。每次结果引用完整双流工件与实际容器约束；成功事实必须有succeeded动作、归属资源已removed且实际Running=false、同一冻结输入/Profile。验证记录、状态CAS与事件同事务，取消先赢不verified。

真实首轮基线1 failed/2 passed：容器正确阻塞，没有假称复现；Windows Docker在较深的临时挂载位置对/workspace/src返回EIO，引发目标模块收集失败。没有关闭安全选项或修改Windows配置；把临时验证位置缩短后3 passed（11.51秒），再将位置限定回原task拥有目录的短v/随机子目录并重复真实验证。深路径EIO根因未完全定位，不笼统声称Windows任意长路径均支持；发生挂载错误仍blocked，不宿主回退。原失败SQLite/工件/容器检查证据保留。

本地数据库/事件/JUnit/verdict/克隆及Profile测试64 passed/1 opt-in Docker skipped（9.83秒）；任务状态/资源/原分发器扩大回归117 passed（21.57秒）；Ruff导入格式两项修正后通过。固定基线镜像sha256:ee617478c548dd542e3031eab9bacec72e44bacf4ae2941fb946d1dcd6467a31，实际runner/config hash由容器返回并与控制面冻结值比较。其余F008子任务未完成，未宣称独立修复完整闭环。


路径复测补充：原task拥有目录的短v/随机目录仍出现真实EIO（1 failed/2 deselected），没有把首次通过当永久修复。当前改用明确控制DB同级verification/随机目录，并检查不得进入原source仓库，保持输入源码不变；实际挂载文件路径从192/204（字符/UTF8字节）降至188/200后，基线再次1 passed/2 deselected（6.55秒）。这只是实测位置差异，不断言通用MAX_PATH根因；Docker专项后续仍要完整复验。每次验证在资源记录及结果中保存不含绝对个人路径的workspace ID，可由受控状态根恢复。

F008.2最终当前控制状态位置组合验证65 passed（14.73秒，含真实Docker失败基线）；本轮专门复核并修正Profile绑定跨输入、非有限JSON、资产链接/硬链接/大小、成功提交前资源/动作事实、资源恢复workspace ID记录等边界。真实基线判为reproduced且原通过项保持、任务回到running，容器removed，重复run_baseline明确拒绝重放。准备本地子任务Commit；整体F008尚待.3–.8及完整远端验收。

F008.3设计：把资产检查集中到Integrity模块；从冻结Git树自动枚举测试/runner/config及显式protected范围，不允许Profile遗漏关键资产。检查新增/删除/链接/硬链接/内容hash/可写重叠，固定runner/config哈希不变；只作字节和Git对象检查，不在宿主导入目标代码。

F008.3实现集中IntegrityChecker函数：所有测试/runner/config与显式protected资产均须声明；freeze_profile从固定Git对象自动枚举、冻结并立即检查，Profile不可遗漏配置或把资产声明为可写。candidate_files统一拒绝链接/硬链接，额外测试/config、删除/改hash/内容均失败。测试夹具迁入已有integration/conftest复用，未建第二套夹具队列。首轮10通过1 Docker选测跳过；扩展配置遗漏/可写负向测试后重测。

F008.3扩展后10项资产负向检查通过（28.47秒），包含配置遗漏/声明可写、测试篡改/删除/新增、hash错、硬链接和runner/config变化；原有效断言未放宽。实际基线再次验证后本地提交，不Push完整功能。

F008.4设计：要求已持久化且工件完整的reproduced基线；F002生成允许patch并冻结候选hash，空patch/保护路径拒绝；新基线用可信Git apply重建，重新导出的patch SHA及完整候选树hash必须一致。patch加入同任务F005工件并校验原始SHA，避免预览截断或候选缓存成为裁判；用户并发修改保留并阻塞，verified只引用确实验证的固定patch。

F008.4真实Docker三项通过（52.45秒）：同一失败基线后空patch拒绝、错误patch判failed并保留running、正确标准patch独立verified；允许新增源码从新Git基线重建并通过；提交判定前用户并发改动被保留且blocked。fresh重导出的patch SHA与完整候选hash均匹配，结果引用F005完整原始patch工件。首轮缺verify_patch方法产生真实TDD失败，未删断言。基线工件损坏会在新动作前失败，另行补测。

工件损坏负向首轮1 failed/3 deselected（8.05秒）：实际EvidenceError已拒绝损坏工件，测试错期望ValueError；这是测试类型错误。97124b9保留，F008.4退回待审，修正为精确EvidenceError且保留hash mismatch及无新执行断言，整体重测后再本地验收。

F008.4修复类型断言后四项真实Docker补丁测试全部通过（66.12秒），JUnit持久化到F008-patch-final.xml；保留空/错/正确/新增源码/并发修改/损坏工件全部断言。只有此轮重测通过后恢复LOCAL_COMPLETED，追加独立修复提交，不改写97124b9历史。

F008.5设计：集中严格解析Frame与JUnit，覆盖UTF8/DTD/实体/重复case/xfail/集合及退出码异常、坏JSON/NaN/递归/额外字段/日志截断与零收集；错误仅固定reason code，不把不可信body写状态。记录实际Entrypoint/Cmd的hash并核对固定命令，不输出完整敏感argv。保持同一runner/Profile/image和单真实Backend，更新涉及runner哈希的文件后构建新固定镜像实测。

F008.5当前验证：64项JUnit/Frame/verdict单测通过（0.52秒），涵盖UTF16实体绕过、非UTF8声明、重复属性/集合、aggregate统计造假、NaN/递归/重复JSON字段/假bool/额外字段/日志超限、零收集与逐项报告不一致。完整新固定镜像sha256:bc6354c072d3f9d4148911ec0abd9c8e7b7ad2ac893363cbefaa7b123d066280（wheel SHA 84bb15adb4d1746b8bd0609cdf7c0c682e1f53b5607557c35962bc7596c5c071）真实组合19 passed（131.15秒），包含原F007全部12项与F008基线/patch等回归；所有资源仍按实际ID/owner清理。核验实际Entrypoint/Cmd hash，但不把完整argv放入报告；输出每个引用（含stderr/patch）都重新核对文件hash/完整性。失败仅保存固定reason code，坏payload不成为SQLite事实。Ruff通过，准备独立本地Commit，不提前标整个F008完成。

F008.6设计：TaskController仅编排原Agent.chat，不重写推理Loop；同SQLite预算/独占lease与匹配固定镜像，基线复现后才进入有限候选反馈，重复patch/空patch/基础设施错误停止。产品写审批保持F004精确作用域：仅显式的可信ScopedWriteApproval计划可预先记录操作批准，模型/Skills不能授予权限。每个平衡对话步骤复用原Session原子保存并在SQLite记录内容hash/归属，异常停止不重放。报告由验证事实/完整工件判定，不从模型话术或task标签直接复制verified。默认离线ScriptedModel，真实API需产品显式allow-api但本开发不调用。


F008.6当前实现：TaskController调用原Agent.chat，每个候选独立Verifier；首次真实6项通过（81.96秒），覆盖读取/授权写/独立verified、错误首候选反馈第二候选、假完成话术、未经批准写、请求预算、既有owner不抢占。逐步Session复用原save_session原子保存，只生成本任务随机ID；平衡对话检查、已知秘密脱敏、SQLite checkpoint hash/归属与lease heartbeat防旧owner覆盖。所有模型尝试（含摘要）仍经BudgetedModelClient，ScriptedModel只读JSON数据、不执行脚本、不伪造usage或费用。

task run新增显式入口：必须已有注册DB与可信profiles/verification-profile、选择--script离线或产品--allow-api；控制配置/状态不允许位于目标source/task，输出必须新目录。写审批只来自显式精确approval-plan且绑定写前SHA，不是全局yes；默认未知写仍blocked。产品API功能仅实现接口，本轮所有开发验证均未调用外部付费模型；--allow-api不等于Codex开发获得调用授权。

ReportBuilder新增验证/Profile/资源快照，从真实动作/退出/JUnit/资产/Profile/patch完整工件重新判断；任务标签和模型话术不直接赋予verified。导出的是确实验证的patch工件，当前候选以后变化不能替换它；任意必要工件损坏降为unknown。报告不上传、不重新运行模型/测试。原证据/预算/任务状态扩大回归159 passed（34.87秒），离线Scripted解析7 passed；加入CLI/报告/损坏工件与心跳后真实组合重测中。

F008.6最终当前验证：真实Controller/CLI/报告7 passed（106.41秒），模拟401异常1 passed（21.85秒，payload不入事件或返回值），新增fencing纯SQLite1 passed（2.78秒），fencing后真实成功闭环/CLI再验2 passed（39.78秒）；任务/审批/Scripted扩大回归154 passed（69.36秒），已知凭据参数提前拒绝等资源测试5 passed（10.55秒），Ruff通过。检查发现新写入参数可能携带已知凭据，已在Docker准入/资源意图前按结构化参数脱敏比较拒绝；Issue提供给模型前也做已知值脱敏，不放宽路径/审批。Session落盘后发布checkpoint、链接Session与run.started均校验当前lease，generation入审计，旧owner不能发布新断点。

当前CLI离线体验：先已有task create/register，再`mendtrace task run --task-id <id> --managed-root <root> --database <SQLite> --profiles <可信catalog> --verification-profile <冻结JSON> --script <离线responses.json> --approval-plan <显式精确写意图JSON> --output <新目录>`；Docker需实际可用，不自动安装/宿主回退。API凭据只由产品显式--allow-api和可信配置启用，开发测试始终Scripted/本地HTTP，禁止以此绕过Plus额度。正常成功exit0，失败/阻塞/未知exit2；export只读，可把工件损坏后的结果降为unknown。

F008.7设计：增加只读Session checkpoint完整性检查和TaskController.resume资源评估，不抢owner、不改未确认动作、不重放写操作；真实取消、Session落盘失败、验证记录事务失败保留已完成patch与工件。F003.6的实际有限接管/恢复依原队列在F008完整验收后联调，当前只提供安全评估和证据，不偷放宽跨功能门禁。

F008.7验证：真实Docker四项通过（64.06秒）：Session保存失败保留已成功patch且停止后续模型；Session篡改不加载不删除；取消后返回的模型工具调用不执行；候选验证审计事务故障回滚verdict/状态且检查不重放。额外真实三项通过（49.81秒）：所有独立测试通过后取消仍先赢、Session文件已写而SQLite receipt失败时文件保留但不恢复、stderr工件损坏阻止verified。纯SQLite/文件checkpoint模型与角色绑定1 passed（2.44秒），未运行模型或Docker；非平衡/system角色和模型标签篡改明确UNVERIFIED，不据会话数据自行切换模型。新增receipt绑定input hash/model/generation，旧receipt缺model时仅标模型未知，不伪造确认。Ruff通过。

TaskController.resume现在只做真实Docker资源/Session/SQLite评估并标execution_started=false；实际接管与已完成动作/验证的有限恢复仍依原F003.6后置联调，不因过期owner或checkpoint文件存在直接重跑写动作。暂停和失败成果均保留，未删除用户修改、未修改定时任务或系统配置。
