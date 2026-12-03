# MendTrace 工程进度

更新：2026-12-03（Asia/Shanghai）。版本0.1.0；未发布PyPI/Release。
当前阶段：F001—F012均已完成远端验收；F012源码ae5db00对应CI47051975006全部16作业成功，最终系统8例全部verified且报告复算通过；定时任务未操作。权威状态见
[任务队列](docs/development/task_index.md)，范围/依赖以PLANS及阶段七规格为准。

## 独立审计（2026-12-03，本轮结果另记）

从 develop/ae13649 开始重新核验；历史验收不代替本轮结果。发现并修复 Config repr 包含凭据的风险，
新增假密钥测试2项通过；补正当前架构、计划历史时点及依赖说明。独立公开快照镜像构建通过，
全新虚拟环境安装wheel，124源码一致、附加43 passed/1 skipped/1 warning；候选Gitleaks无命中。
公开源码完整回归1440 passed/67 skipped/1 deselected，另增工程链接2项通过；Docker92 passed，
新八题8/8准入及verified，16脚本请求/24动作/0工具失败，报告复算无问题。原工作区两次回归均仅有
未跟踪草稿导致的统计断言失败；公开快照旧链接检查误报已修复并单独复验。Ruff/编译/依赖/Demo通过。
最终源码516edb6已普通push develop，CI47073537419全16作业success：Windows1442通过，
Linux/macOS1444通过，指定Docker92通过；新增4测试进入完整矩阵。全项目逐行/核心文档全文审查未完整覆盖，
真实模型效果未测，不放行正式发布。main仍c5d1127，未创建Release。
本轮五份报告入口 [docs/audit/AUDIT_REPORT.md](docs/audit/AUDIT_REPORT.md)。既有未跟踪 model_factory.py 保留、不提交。

## F012 确认式Memory完整验收（2026-12-03）

七个子任务分别提交并完成集中验收：SQLite v8表/修订、提案及人工确认、仓库/commit/TTL过滤、
显式关键词检索、更新重新确认/禁用/到期清理/删除、来源和F006预算上下文、固定无/有Memory对照。
公开源码最终1438 passed/67 skipped/1 deselected，工程/Ruff/编译/依赖/Demo通过；
真实Docker链路含来源确认→重启→另一Worktree召回与工件损坏拒绝；固定对照双方verified各2次脚本调用。
公开wheel124个源码文件一致，安装wheel57 passed/1 warning，Build/Twine及敏感检查通过。
最终源码普通push develop并核验精确CI：Linux/macOS/Windows、Python3.10—3.13等16作业全部成功，
其中指定Docker92 passed143.18秒。原无关未跟踪模块保留且未进入公开提交或包。
首次失败与修复记录见[F012中文学习笔记](docs/development/F012-memory.md)，
系统检查及20问答见[系统验收](docs/development/system-acceptance.md)。不声称真实模型效果或用户已经掌握。
CI证据：https://github.com/fuqiangwang123/MendTrace/actions/runs/47051975006 。main未合并，未发布Release/PyPI。
系统最终8个冻结合成任务8/8准入及verified，16次脚本请求、24动作、0工具失败，报告复算无证据问题。
准入加运行338.437秒；不据此宣称真实模型修复效果、Token收益或生产性能。完整20问答已交付系统验收文档。

## 已核验基线与授权

- 独立根7f62565f3f8e1c7f9339a5899777923978dc8ff4已发布；后续发布记录1b77f839，
  可执行位修复c5d11272d52db149e0d57300d5fbb33ad33c9fd6已在本地/远端main一致核验。
- 当前从该干净基线建立develop；最初.gitignore/PROGRESS修改已由1b77f839保留，不覆盖或丢弃。
  原上游CoreCoder0.23.0/8844c683af626ceef03ad31e6d34a9c234fc540b、MIT及准确来源保留；
  旧Git链与完整备份仅本地，不重新导入、不重写历史。
- 正式远端为https://github.com/fuqiangwang123/MendTrace.git，Public已由用户明确确认；
  Private不再是push条件。项目Git身份已核验，不记录私人邮箱/Token。
- 用户已授权合格子任务真实commit及普通push develop；禁止强推、改远端历史、自动merge main、
  改可见性。开发备份不等于产品自动push目标仓库。

## 本次准备成果

- 17份原始输入本地归档/hash；incoming_specs仍忽略，不上传。
- 十二份原26节规格保留，增量补充需求；逐条映射见
  [requirement_mapping](docs/development/requirement_mapping.md)。
- 唯一queue展开74个子任务，保留12功能/38直接依赖；实现授权全部false。
  F003基础与后置真实恢复门槛分开，避免依赖环和提前宣称恢复完成。
- AGENTS/PLANS/公共workflow/相关开发Skills已按最新授权统一；新增continuous-development，
  仅调度/恢复入口，不实现产品Skills Runtime。ADR0008记录冲突处理与授权。
- 现有CI增加develop/PR、并发取消和文档轻量门禁；产品代码、原测试未改。
- 自动化只保存草案/锁协议/checkpoint与学习模板，未创建或启用定时任务，未实现锁服务。
  没有设置开发周期、每日投入、期限，没有额外付费API/额度购买或系统设置变更。

## 验证与限制

计划调查阶段普通权限完整离线515 passed、1 skipped、1 deselected（73.25秒）；
Ruff/compileall/pip check与39文档/77链接/12规格/38依赖通过。
受限沙箱128 failed/387 passed记录保留，失败涉及本地通信、Bash和硬链接；
普通权限同断言复核通过，测试服务异常提示保留，不伪造完全无诊断。

本次准备变更：完整离线515 passed、1 skipped、1 deselected（74.08秒）；
Ruff/compileall/pip check及工程检查通过，6个Skills官方quick_validate通过；
17个CI分流/隐私路径/队列环/未知依赖/重复ID/假完成负向场景通过。
41份文档、94链接、12规格、38功能依赖、74子任务图检查通过。
53个产品/原测试Python文件和17个原始输入hash未变。
构建先因当前环境无Hatchling而失败，保留记录；随后仅在临时隔离环境使用既定Hatchling1.27.0，
sdist/wheel、Twine及私有目录排除检查通过，项目运行依赖未改。
公开候选121文件Gitleaks无命中；不能据无命中保证绝对无秘密。
基线CI46442673211后续真实查询completed/success；准备提交的SHA、push及CI另在收尾记录，
不把main基线成功冒称本次develop成功。
Actions用量API返回404并提示user scope不足，记UNVERIFIED；不扩scope或购买额度。
模型本地配置gpt-6.1-sol/high与缓存选项已检查，实际聊天/自动强度切换仍UNVERIFIED；
无automation_update入口，不伪造已配置或已切换。

## 当前实现和下一步

已有Agent/LLM/Context/Tools、Plan/审批、Hooks/MCP、Session/Checkpoint、流式/重试等内核继续复用；
SQLite任务真源、Docker执行、独立Verifier、领域评测、产品Skills/RepoMap/Memory尚未实现。
真实模型、Docker、外部MCP和新增效果未验证，Mock通过不等于真实修复率。

后续全自动开发授权已收到：常规技术方案/代码及测试审查由Codex自行完成，不需逐项人工确认，
不再要求额外人工监督试运行；无法自动切换推理强度时，统一GPT-6.1 Sol + High，
调度频率已指定每6小时。当前按2026-12-01最新指令先完成准备收尾，不开始F001。
queue中execution_authorized=false是导入版尚未下发执行的状态，不表示用户未提供后续授权；
自动化启动阶段需要同步该状态及旧workflow/Skills中的人工门槛和Medium默认，不能按旧规则反复索要授权。

## 准备阶段真实收尾

- 准备提交：3688fa8508880a52e46e522d7426defd66cfae0b，
  docs(workflow): import approved development requirements，28文件，已普通push origin/develop；
  远端SHA查询一致。main保持c5d11272d52db149e0d57300d5fbb33ad33c9fd6。
- 同期已有流程提交b1655cbc2a6b50b87030ec68087ce6542d04d3e9记录基线CI成功，
  本轮保留其历史/结论，未改写；该提交不是本轮创建。
- 准备提交的[CI 46447328976](https://github.com/fuqiangwang123/MendTrace/actions/runs/46447328976)
  已真实completed/success，15/15任务成功（scope、lint、package及三OS×四Python），无失败。
  package实际完成本轮wheel安装验证；不将本地历史wheel结果冒充本轮。
- 本收尾仅补PROGRESS，后续文档提交的CI应按实际分流只做工程门禁；其SHA由Git查询，
  不在同一提交内伪造自引用。代码全矩阵验收以上述3688fa8为证据。
- 本轮准备完成，不等于业务功能完成或学习掌握。后续自动化开发授权已收到，本轮只收尾。
  锁/恢复目前是协议与模板，尚无运行验证；自动化平台任务没有创建或启用。
- 2026-12-01恢复时重新核验远端develop/main与上述SHA一致，准备CI最终15/15成功。
  当前会话仍未提供automation_update或本地计划任务管理工具；草案不等于已配置任务，
  不能承诺额度重置自动唤醒聊天，额度重置时刻/余量及调度器重试行为均未验证。
  当前交互会话的权限不代表未来定时任务权限已验证；未改系统配置或借API Key绕过订阅额度。

## 持续开发启动（2026-12-01）

用户已明确要求执行此前完整自动开发指令。本轮开始下发74任务持续授权，取消常规逐项人工审批/
代码审查和额外监督试运行；正常开发模式自行保存设计，保持原安全、依赖和技术验收。
默认统一GPT-6.1 Sol/High，周期每6小时。平台任务是否创建单独记录，不能将Prompt当配置。

开发守卫已实现，12个真实竞争/崩溃/原子写故障/owner及选择测试通过；本轮持锁运行。
已开始F001.1，版本化ToolResult/ArtifactRef契约及35个离线目标用例通过，Ruff通过；
仅此子任务，原工具/Agent尚未接入，不将整个F001标完成。设计/学习记录见
[F001.1记录](docs/development/F001.1-result-contract.md)。
完整离线回归562 passed、1 skipped、1 deselected；Ruff/compileall/pip check与工程门禁通过。
证据.local/verification/run-3nsehelr/commands.json及pytest.xml；HTTP测试夹具stderr异常保留。
当前Codex专门完成代码/测试质量审查，修复问题并重测；不是独立Agent审查。commit/push/CI待实际收尾。
客户端本轮界面实际显示GPT-6.1 Sol、高；计划任务创建表单支持本地运行及显式模型/强度，尚未保存。
CLI确认ChatGPT登录；项目配置已写，不改全局设置；只读app-server发现6项目Skills及Sol所需强度，
权限读回仍是既有global danger-full-access，新项目权限默认是否被采用未证实。
当前无automation_update，UIAutomation只读探测未找到可用导航，前台非本应用时未捕获无关窗口；
真实计划任务/首次调度运行/额度后重调度仍未验证。一次性操作见
[启动检查](docs/development/automation_startup.md)。

## 启动提交、远端CI与原生计划保存

- df60588c0cb6726d5b5d64b0f92fc0aff1e92f07已普通push develop并核对远端一致，main未变。
  21文件含契约/守卫/测试/学习文档/授权工作流；130公开候选及新增提交Gitleaks无命中。
- CI46576140054暴露清理末尾空行后物理源码行数记录过期；实际契约/守卫断言无失败，
  不将该CI当通过。重新生成code_metrics.md为3898物理行，对应test_core断言本地1 passed。
  增加源码清单文档进入完整CI触发范围，修复提交后再查全矩阵，不删测试或降低断言。
- 原生定时任务已真实保存并启用，名称“MendTrace持续开发”，每6小时，界面显示下次18:30，
  高级配置已核验本机运行、GPT-6.1 Sol、高、每轮新聊天关闭。没有系统调度器或私写客户端配置。
  创建聊天只确认计划已保存；尚非首轮代码执行，真实cwd/权限/额度后恢复仍待核验。
  UI未暴露内部ID，不伪造；本地证据.local/development/schedule_state.json。

- 进一步负向检查发现旧工程门禁只要求证据/提交，未约束COMPLETED时的CI/备份/依赖。
  已补严格检查及6个真实策略用例，禁止CI_FAILED/待Push/短SHA/空证据/未完成依赖标完成。
  修复后完整本地回归568 passed、1 skipped、1 deselected，Ruff/compileall/pip check/工程门禁通过；
  证据.local/verification/run-tuozvlrn；HTTP夹具stderr异常保留，resource/live限制不变。


## F001.1实际验收与交互收尾（2026-12-01）

- 实现提交df60588c0cb6726d5b5d64b0f92fc0aff1e92f07；修复提交
  7435c43c64eb7129b52c4b650b8f584baba67ecd已在Public origin/develop重新核对一致。
  [修复CI46577266846](https://github.com/fuqiangwang123/MendTrace/actions/runs/46577266846)
  经实际GitHub API查询completed/success，15/15成功（scope、lint、package、三OS×四Python）。
  原失败CI46576140054因物理源码行数记录过期而失败，历史保留，未将它改称通过。
- 唯一queue仅将F001.1设为COMPLETED、CI SUCCESS、PUSH_VERIFIED；记录的是实际修复SHA，
  不是尚未生成的本回执SHA。原本地最终568 passed、1 skipped、1 deselected证据保留；
  本轮再次运行scripts/verify.py：568 passed、1 skipped、1 deselected（82.52秒），
  Ruff/compileall/pip check/工程门禁全部通过，证据.local/verification/run-vdsdu8sz；
  HTTP测试夹具stderr异常仍保留。仅修改queue、PROGRESS和契约学习记录，
  回执提交/推送及其轻量CI另记本地原子checkpoint。
- 恢复先核验干净工作区、旧owner CLOSED、原checkpoint、Git身份及远端，再持有新OS锁；
  本次真实命令可读写项目并保存checkpoint，没有调整系统安全配置或绕过客户端审批。
  客户端截图底部实际显示GPT-6.1 Sol、高，已保存计划配置同样请求Sol/High；
  进程自身模型/推理强度无法读回，单独记UNVERIFIED，未宣称自动切换。
- 这是用户请求的交互恢复收尾，不是定时任务首轮执行证据；实际调度、权限继承及额度后恢复仍待验证。
  未开始F001.2；未接Agent/工具执行，SQLite、Docker隔离和真实修复评测仍按后续依赖实现。
  本轮不调用付费模型、不增装依赖、不修改workflow或main，保持许可证及上游来源。

## F001.2 开发（2026-12-01）

独立Schema注册/参数校验已实现，保留旧Agent和Tool.execute接口。17个新增用例通过；完整离线回归585 passed、1 skipped、1 deselected，Ruff/compileall/pip check通过。证据.local/verification/run-pkv29dx1。专门自审检查快照、参数默认值、签名和引用禁取、错误脱敏；保留HTTP夹具stderr/resource与live限制。整个F001未完成，当前等待提交备份和CI。中文源码学习见docs/development/F001.2-validation.md。

F001.2实现提交cba899f9fcdf29b8ebaf5cff19ad5cbb8022d026已普通Push；完整CI46582389921实际15/15成功。F001整体未完成；下一项F001.3。

## 三级开发规则同步（2026-12-01）

用户已自行修改保存定时任务，本轮只改项目规则，未操作平台配置，固定GPT-6.1 Sol/High、仅Plus内Codex。
子任务局部验收/自审/安全/修复重测/进度断点/本地Commit，默认不全量回归或Push；高风险扩大验证。
完整功能集中需求验收、功能/集成/全量回归、适用评测/SQLite/Docker、全审查和中文学习文档后Commit/Push develop并验CI；CI未过功能不完成。
全部功能后最终系统/跨平台/性能/安全/Docker/Agent综合评测/打包/文档验收，不自动合并main。
唯一74子任务和38依赖保留；新增LOCAL_COMPLETED及原12功能验收门禁，旧checkpoint/状态兼容；F003基础与后置恢复门槛保留。
开始时核验HEAD f0b132d的CI46582914042为success（scope成功/3按回执分流跳过），实现CI46582389921历史15/15成功。
F001/F002未提交业务代码与测试、批次设计及code_metrics改动已保全，不在本规则提交中，不继续开发、不宣称完成。
现有业务测试此前有1项Windows默认编码读取失败待后续业务轮次修复，本轮不改该测试或业务实现。
规则校验/提交/Push及对应CI结果保存在本地.local/rules-sync，实际执行后补记，不预填通过。

### 三级规则同步实际验证结果

- 规则提交383bd30d667bf456771127ae5694d36d88b0b4d1已普通Push develop且远端SHA一致，main未变。
- 仅含15个现有规则/Skills/工程门禁及其测试/CI文件；未提交F001/F002业务源码或原批次状态变动。
- 本地工作流/锁恢复/状态兼容29测试通过；6 Skills格式校验、6 CI分流场景通过；
  74子任务记录与38依赖保留，旧checkpoint可往返恢复，F003基础门槛避免后置恢复依赖环。
- 拟提交纯规则快照工程门禁45文档/96链接/12规格/74子任务/38依赖无问题；
  当前含业务WIP工作区的工程门禁46文档/96链接/12规格/74子任务/38依赖同样通过。
- [规则完整CI46628117902](https://github.com/fuqiangwang123/MendTrace/actions/runs/46628117902)
  实际completed/success，15/15成功（三OS×四Python、scope、lint、package）。没有关闭工作流/删测试/降断言。
- 候选快照及新增提交历史Gitleaks无命中；业务WIP哈希保全验证通过，仍在本地待后续验收。
  规则验证针对本次提交，不将先前业务WIP的未完成测试宣称通过；本轮没有新增业务开发或任何平台定时任务操作。

F001.3：局部测试、自审和安全检查通过；准备真实本地Commit，不Push。feat(tools): return explicit structured operation outcomes。完整验收仍待功能门禁。

F001.4：局部测试、自审和安全检查通过；准备真实本地Commit，不Push。fix(llm): preserve invalid streamed tool arguments。完整验收仍待功能门禁。

F001.5：局部测试、自审和安全检查通过；准备真实本地Commit，不Push。feat(agent): validate and correlate structured tool results。完整验收仍待功能门禁。

F001.5：局部测试、自审和安全检查通过；准备真实本地Commit，不Push。fix(tools): preserve positional calls and interrupted history。完整验收仍待功能门禁。

## F001集中验收（2026-12-01）

627 passed、1 skipped、1 deselected；Ruff/compileall/pip check/工程检查及离线demo通过。
sdist/wheel、Twine、隐私内容检查通过；全功能代码/测试质量审查修复了位置参数和中断记录兼容。
子任务实际Commit为d30b7e3、2a9222b、eb73de2，补充修复f443080；待普通Push及对应远端CI，未提前标完整功能COMPLETED。
SQLite、Docker后端、真实模型效果不属于本功能验收，不冒称已验证；未调用付费API。

F001完整功能远端验收：67caeca3fa8196b2a97664bd42d4510766eea16b，[CI 46632142473](https://github.com/fuqiangwang123/MendTrace/actions/runs/46632142473)，15/15 jobs success；远端develop SHA已一致核验。全部子任务及完整功能门禁现为COMPLETED。

F001安装wheel独立验证：31个Python源码一致，43 passed、1 skipped；先补装隔离wheel环境缺失的既定jsonschema/referencing依赖后通过，未修改全局环境。

F002.1：局部测试、自审和安全检查通过；准备真实本地Commit，不Push。feat(task): freeze versioned inputs and trusted profile references。完整验收仍待功能门禁。

F002.2：局部测试、自审和安全检查通过；准备真实本地Commit，不Push。feat(git): inspect fixed baselines without touching source state。完整验收仍待功能门禁。

F002.1：局部测试、自审和安全检查通过；准备真实本地Commit，不Push。fix(task): bound documents and preserve frozen spec replacement。完整验收仍待功能门禁。

F002.3：局部测试、自审和安全检查通过；准备真实本地Commit，不Push。feat(workspace): isolate owned worktrees and patch object storage。完整验收仍待功能门禁。

F002.4：局部测试、自审和安全检查通过；准备真实本地Commit，不Push。feat(patch): guard multi-file edits and export complete candidate diffs。完整验收仍待功能门禁。

F002.5：局部测试、自审和安全检查通过；准备真实本地Commit，不Push。feat(task): expose offline workspace lifecycle and safe cleanup。完整验收仍待功能门禁。

## F002集中验收（2026-12-01）

TaskSpec、只读Git/dirty、无hardlink托管缓存及detached Worktree、完整patch和guarded编辑/撤销、归属保留/安全清理、离线task CLI已实现。
实际子任务Commit：F002.1 f4fdd5b，F002.2 f32d3f5，F002.3 65ac01e，F002.4 9d32d3f，F002.5 0d17d04。
局部测试及专门审查修复后，全量694 passed、2 skipped、1 deselected（216.95秒）；新增属性场景另1 passed。
Ruff/compileall/pip check/工程检查/demo、构建/Twine/分发隐私、独立wheel检查通过，39源码一致、资源测试43 passed/1 skipped。
学习文档见[完整F002说明](docs/development/F002-task-workspace.md)。工作区仍只在develop；全功能远端CI待验，尚不标COMPLETED。
原12功能/38依赖/74子任务、SQLite真源及后续Docker独立验证要求未变；无付费API，无定时任务平台操作。

F002.2：局部测试、自审和安全检查通过；准备真实本地Commit，不Push。fix(git): reject standalone promisor repository configuration。完整验收仍待功能门禁。

F002最终补充：c235e012c8a0b025165e57aaa2ab773120b62c80拒绝独立promisor配置，相关34 passed。
最终全量696 passed、2 skipped、1 deselected（205.87秒），验证证据.local/verification/run-xtyzs97w；最新wheel及旧/新CLI通过。
上一源码184f4e8的CI46635978441成功；最后补丁仍需随最新Push核验CI，不冒用旧CI完成当前源码验收。

F002完整功能远端验收：eb11459e124a807d7679d7390438184cb91dd895，[CI 46637153766](https://github.com/fuqiangwang123/MendTrace/actions/runs/46637153766)，15/15 jobs success；远端develop SHA已一致核验。全部子任务及完整功能门禁现为COMPLETED。

本轮收尾：F001/F002共10个正式子任务均COMPLETED，最新F002源码eb11459e124a807d7679d7390438184cb91dd895的CI46637153766全部15项成功。
最终本地696 passed、2 skipped、1 deselected；学习文档和规范/依赖保持一致。后续从F003.1的SQLite任务状态基础继续，本轮无F003开发。
定时任务配置未读取或修改；未购买额度、充值或调用额外付费模型API；main未合并。

## F003.1迁移基础（2026-12-01）

已实现SQLite版本1的9张基础表、外键、短事务/rollback、有限锁等待、迁移checksum及DDL一致性检查；未知/损坏数据库拒绝且保留。
真实临时数据库测试10项通过，另源码清单回归1项通过；Ruff与git diff --check通过。
测试含两个独立进程初始化、外键/延迟约束、事务与DDL中断回滚、未来版本及checksum/DDL篡改、损坏文件保留。
自审检查连接finally关闭、参数化SQL、初始化互斥、版本提交原子性；未接入模型/外部副作用。
本子任务仅本地提交，不Push、不称完整功能完成。F003.2—.5尚待实现，.6仍依赖F007/F008真实恢复联调；F004/F005未开始。

F003.1实际本地提交：0e420b5e7419603d94dfdabb74ac76d5a9979212；状态LOCAL_COMPLETED，远端未推送。下一项F003.2；F003基础门禁仍PENDING，F004/F005不提前放行。

## Docker环境限制（用户确认，2026-12-01）

Windows未安装Docker Desktop，真实Linux容器验证暂未执行。F003.6及后续容器验收记PENDING_DOCKER_VERIFICATION，待用户通知安装启动后统一补测。
不安装Docker/WSL、不改系统环境、不反复询问、不把待测项计为通过；开发完成与完整验收分开。继续非Docker依赖任务，禁止宿主执行回退。

F003基础增量：状态机/CAS、动作意图与结果、fenced lease/取消、只读恢复检查协议和SQLite CLI已实现；局部126 passed，Ruff通过。
含完整状态矩阵、进程竞争、重开SQLite及真实Worktree；专门自审补上未确认动作阻止继续执行。基础整体集中回归/CI仍待验，F003.6仍待Docker及后端联调。

F003基础最终集中验收：822 passed、2 skipped、1 deselected（244.77秒）；Ruff/compileall/pip check/工程门禁/demo通过。
构建、Twine、分发隐私、安装wheel（45源码、资源43 passed/1 skipped）和持续开发Skill校验通过。
学习文档docs/development/F003-state.md；完整F003仍有后端联调及Docker待测，不提前标全部验收。基础门禁待远端CI。

F003基础远端验收：源码41f23fe9a6606340e8870f17b17b9d94033d0d75，[CI 46643143559](https://github.com/fuqiangwang123/MendTrace/actions/runs/46643143559)全部15项成功，远端SHA一致。F003.1—.5及foundation门禁COMPLETED；整体F003仍IN_PROGRESS，.6后端联调/Docker待补。下一项F004.1。


## 定时恢复F004.1路径边界（2026-12-02）

本轮真实取得OS锁，旧ACTIVE owner由guard归档，未按TTL清锁；基线4d70c43的CI46643857694实际success。
上轮F004的Agent/MCP/SQLite/分发器/审批等未提交改动已逐文件备份和哈希保全，本轮仅恢复可独立验证的路径模块，
未将这些广泛WIP一并提交或声称完成。复用既有PathMapper，不重复实现路径体系。
局部96 passed：路径/TaskSpec/开发队列和守卫回归、真实托管Worktree集成；Ruff通过。
路径测试包含UNC/盘符/穿越/大小写、硬链接、Windows真实junction及执行前替换、保护路径和文件hash变化。
新增负向测试实际发现空glob和控制字符未被拒绝，3 failed/35 passed后补最小校验，再全局部重测通过。
首次夹具错误把保护路径放入可写目录，触发TaskSpec既有保护；改为合法互斥范围，另外明确断言重叠仍被拒绝。
专门代码/测试质量自审检查只读无副作用、保留输入错误、相对路径和未知文件hash；未删除断言。
本轮仅本地Conventional Commit，不Push、不触发远程CI。真实提交SHA事后保存在本地同run-id checkpoint。
F004.1仍IN_PROGRESS：Operation规范化与现有策略操作快照共用接入待恢复，F004未验收，F004.2不放行。
不调用模型API；运行模型/强度自身读回UNVERIFIED，未切换模型。Docker补测仍PENDING_DOCKER_VERIFICATION。

本轮拟提交独立快照追加扩大验证：124 passed（含原权限/Plan/安全矩阵、源码清单回归），
全候选Ruff及工程门禁通过（49文档/104链接/12规格/74子任务/38依赖），Gitleaks无命中。
候选未包含其他F004 WIP，源码清单只按本次可提交快照重算；运行中工作区的其他WIP仍未验收。


## F004.1操作规范化收尾（2026-12-02）

在e2a5785路径边界基础上，提取原未提交PolicyEngine中的操作快照算法到policy/operations.py，复用TaskSpec/PathMapper与canonical_json，未新建平行策略体系。
normalize_operation先复制JSON参数，再绑定任务ID、输入版本/hash、工具名、参数hash、规范相对路径、写前文件hash/模式、策略版本、读写/外部/目录能力和登记命令引用。
冻结Operation只保存规范JSON字符串，operation_hash为该快照SHA256，to_dict返回独立副本；参数内容不进入scope，仅保留hash。命令ID只是引用，不授予执行权限。
现有未提交engine改为调用该唯一算法，Plan/任务状态优先级不变；engine和其余Agent/审批/MCP/SQLite/分发器WIP均不随本子任务提交。
实际局部87 passed，含真实SQLite/Worktree分发回归；最终操作单测23 passed，Ruff通过。最初缺模块RED及Ruff失败记录保留，修复后通过，没有删断言或改测试门槛。
专门代码/测试质量自审覆盖字段绑定、嵌套参数修改、字典顺序、导出副本、未知类型/非有限数、bool版本、scope保护和真实文件hash；未宣称实现完整权限系统或OS隔离。
本轮只收尾F004.1并本地提交，不Push；真实SHA在提交后写queue/断点，完整F004门禁仍IN_PROGRESS。
F004.2决策优先级与之后的审批/Agent装配另按队列恢复；Docker仍PENDING_DOCKER_VERIFICATION，不运行模型API，不改平台配置。

F004.1实际实现提交：fe48a56924789e5a93798f58181816f7fd7e4064；先前路径提交e2a5785787e80e62567f19b48e9755ff388b18a3。
独立可提交候选147 passed、完整Ruff与工程门禁通过；只验收F004.1为LOCAL_COMPLETED，未Push、无本次远程CI，不能称完整F004完成。
本地实际SHA写入后续回执而非自引用；下一轮恢复F004.2并审查原engine WIP，其他脏文件哈希保全。

## 自动化连续开发规则同步（2026-12-02）

本轮仅同步规范，未恢复业务开发、未修改业务任务状态，也未操作桌面Automation。
单次触发改为在同一guard hold内连续完成多个依赖就绪单元，保留子任务本地验收/Commit/断点、完整功能集中验收/Push/CI及最终系统验收；真实停止条件及恢复步骤见workflow。
用户已安装Docker Desktop；docker version真实返回Client/Server 29.10.1、desktop-linux、Server Os=linux。只验证CLI与引擎连接，未运行任何业务容器验收或拉取镜像；待验项维持PENDING_DOCKER_VERIFICATION，后续按依赖补测。此前“未安装”内容属于2026-12-01历史记录，不再作为当前环境事实。
已保全11个未提交业务文件的哈希，不将这些WIP混入规范提交。模型/费用/权限/Git安全规则保持，固定GPT-6.1 Sol + High；不购买额外额度，不调用付费模型API。

本次规则验证：工程门禁通过（12规格/38功能依赖/74子任务）；队列/guard回归29 passed，两个修改后Skill官方quick_validate通过，相关工作流脚本/测试Ruff通过，文档Diff无空白错误。
业务WIP的11份文件SHA256、全部任务字段/依赖/完成证据/功能门禁均与修改前一致；队列只更新已有Docker环境说明和正文，不改任务状态。未跑业务全量回归或容器验收，未Push；本次仅独立本地文档Commit。

F004.2局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(policy): enforce task and Plan priority over approvals。

F004.3局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(policy): persist scoped expiring operation approvals。

F004.4局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(dispatch): route controlled calls through one serialized boundary。

F004.5局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(mcp): assemble explicit trusted extensions with minimal environment。

F004.6局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。test(policy): verify scoped approvals and execution-time rejection boundaries。

## F004集中验收（2026-12-02）

F004.1复用既有路径及操作规范化，.2—.6新增策略、SQLite审批、顺序分发、受控文件操作、声明式Hook、可信最小环境MCP和CLI审批。
952 passed、2 skipped、1 deselected；Ruff/compileall/pip check/工程门禁/demo、打包/Twine/分发和安装验证通过。学习文档docs/development/F004-policy.md。
实际本地提交3d19d8b、ff8f0db、d16764f、2d44aa6、01fcc98；敏感扫描后普通Push develop并检查对应CI，待验不标完整功能完成。

F004正式远端验收：源码b5351715dc749f03f19c257db5de07fa62a87320，[CI 46797168022](https://github.com/fuqiangwang123/MendTrace/actions/runs/46797168022)全部15项成功（3 OS×4 Python、lint、package、scope）；develop SHA已真实核对。子任务及功能门禁COMPLETED，继续F005。main不自动合并。

F005.1局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(evidence): persist versioned SQLite audit events and redaction。

F005.2局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(evidence): capture bounded hashed artifacts with transactional quotas。

F005.3局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(evidence): drain concurrent output streams within shared capture budgets。

F005.4局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(evidence): commit action facts and mandatory audit events atomically。

F005.5局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(evidence): export deterministic verified local evidence reports。

F005.6局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。test(evidence): cover quota disk crash redaction and bounded-memory failures。

## F005集中验收进行中（2026-12-02）

F005.1–.6本地提交 b21e159、55d3cd5、e22a0d7、b3bd259、47f0392、1b40e8e；SQLite事件、事务审计、限额工件、双流脱敏捕获、报告/CLI及故障测试已实现，42项功能测试通过。学习与实际设计见docs/development/F005-evidence.md。
真实Docker Linux合成输出各1MiB，捕获总量64KiB且不完整标记/hash正确，容器已清理；这不等于F003恢复/F007隔离/F008独立验证通过。
首次全量994通过/1失败（源码统计文档滞后）/2跳过/1付费测试未选；更新统计后单项通过，完整第二轮进行中。构建、Twine、分发、60源码一致的独立wheel及43通过/1跳过资源回归通过。不删测试、不降低断言、不用付费模型；CI待验不标完整功能完成。

F005第二轮全量实际995 passed、2 skipped、1 deselected（319.81秒）；Ruff/compileall/pip check/工程门禁/离线Demo通过，证据保存在本地verification/run-7gfv0czh。下一步正常Push develop并核验精确SHA对应CI；F006设计已保存、实现须待F005远端门禁通过。

F005.6局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。fix(evidence): derive export filenames from hashes instead of artifact identifiers。

F005最终路径修复818baa1后，全量实际996 passed、2 skipped、1 deselected（299.21秒）；所有verify门禁、重新打包/Twine/分发检查、60源码一致及43通过1跳过独立安装验证通过。原源码6aeaef1远端CI已15/15通过，修复后的源码仍须新的远端CI，暂不标功能COMPLETED。真实Docker超时证据保留、所属容器已按ID/owner核验清理。Windows只读基线+单文件可写覆盖预检通过，基础Python镜像摘要已记录，仅环境准备，不改变F007任务状态。

F005完整功能远端验收：a84d818ad41742b629c745079030edf46828d5ed，[CI 46802942755](https://github.com/fuqiangwang123/MendTrace/actions/runs/46802942755)，15/15 jobs success；远端develop SHA已一致核验。全部子任务及完整功能门禁现为COMPLETED。

F006.1局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(model): define finite controlled budgets and single-attempt capabilities。

用户进一步授权本次连续推进F006–F012，并保留F003.6恢复收尾。软件/环境阻塞集中记录，继续不依赖阻塞项的任务；不据此跳过安全门禁或伪造完成、不安装全局软件、不操作桌面定时任务、不增加任何付费额度/API。

F006.2局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(budget): persist every reserved model attempt and conservative unknown usage。

F006.3局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(model): route summaries through auditable single-attempt budget clients。

F006.4局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(context): rebuild SQLite authority and preserve paired history within complete request budgets。

F006.5局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(model): bound every retry and fallback with persistent shared budgets。

F006.6局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。test(model): verify durable audit failures SDK deadlines and authority-preserving context evaluation。

F006集中验收：全部六子任务本地实现，1068 passed、2 skipped、1 deselected（345.72秒），verify所有门禁通过。本地证据verification/run-meuafuuy；69源码一致、43通过1跳过独立wheel及构建/Twine/分发检查通过。学习/源码/故障与评测见docs/development/F006-context-budget.md；只用本地脚本/HTTP/SSE，无外部付费模型。下一步普通Push并核对精确SHA CI，暂不标COMPLETED；之后继续F007及原依赖队列。

F006完整功能远端验收：cc397f2953f830860261a8a3525697f2924c2ad8，[CI 46808278597](https://github.com/fuqiangwang123/MendTrace/actions/runs/46808278597)，15/15 jobs success；远端develop SHA已一致核验。全部子任务及完整功能门禁现为COMPLETED。

F007.1局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(execution): add read-only local Docker Linux admission without host fallback。

F007.2局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(execution): freeze trusted worker images resources and command profiles。

F007.3局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(execution): isolate read-only baselines and hash-guarded candidate overlays。

F007.4局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(execution): route controlled file tools through strict isolated worker protocol。

F007.5局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(execution): capture owned Docker operations with durable resource intents and cancellation。

F007.6局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(execution): inspect real owned resources and safely clean expired containers without replay。

F007.7局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。test(execution): verify real Linux isolation OOM quotas and mandatory Docker CI。

F007七个子任务已本地提交，完整本地1124 passed/14 skipped/1 deselected；最新固定镜像另行真实Docker12 passed（56.51秒），80源码一致wheel及43通过1跳过资源回归、构建/Twine/分发/安全审查与待推历史7个提交gitleaks通过。证据verification/run-g50dug7l，学习见docs/development/F007-docker.md。准备普通Push及远端16项门禁，尚不标完整COMPLETED。F008/Skills设计暂存本地，未并入此次功能提交；无付费模型调用。

F007完整功能远端验收：4730ad7bbc09d97e14c63ef97dd1022093743bba，[CI 46819431712](https://github.com/fuqiangwang123/MendTrace/actions/runs/46819431712)，16/16 jobs success；远端develop SHA已一致核验。全部子任务及完整功能门禁现为COMPLETED。

F008.1局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(verification): define frozen profiles and deny incomplete or inconsistent verdicts。

F008.2局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(verification): reproduce frozen failed baselines through independent Docker runners and SQLite facts。

F008.3局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(verification): freeze all protected tests configuration and runner assets from Git objects。

F008.4局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(verification): rebuild allowed patches in fresh baselines and preserve verified patch evidence。

F008.4提交97124b9后核验新增损坏工件负向测试失败：产品实际正确抛EvidenceError，测试错误期望ValueError。先前本地完成标记撤回REVIEW_REQUIRED，保留提交历史并追加类型断言修复，全部四项真实Docker补丁测试重跑后才恢复本地完成，不Push、不宣称完整功能完成。

F008.4局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。test(verification): assert typed evidence corruption failures before accepting patches。

F008.5局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(verification): validate bounded runner frames JUnit identities and actual command hashes。

F008.6局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(repair): orchestrate budgeted Agent candidates with scoped approvals sessions and independent reports。

F008.7局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(recovery): inspect durable task checkpoints and reject unsafe interruption replays。

F008.8集中本地验收：全量1213 passed/44 skipped/1 deselected（633.00秒）；指定Docker门禁55 passed，提升竞争先2 failed后2 passed，修复后最终镜像6项复核passed；91Python源码wheel一致/资源43 passed1 skipped；构建/Twine/分发、Ruff/compileall/pip check/工程门禁与demo通过。修复容器完成至候选提升之间lease/取消竞争，短事务复核后才允许写回。远端CI待验，F008未COMPLETED。额度/真实模型效果未查询或测量，无额外付费调用，Desktop定时任务未改。

F008.8局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。test(repair): validate false success and complete independent Docker repair acceptance。

F008全部8子任务已真实本地提交，最终本地子任务878a38762c2ef27e7ad8abcd7824a1aa77d70f75；集中本地验收通过，功能门禁REVIEW_REQUIRED，待普通Push develop及对应16项远端CI，不提前放行F003.6/F009。

F008 macOS CI修复：默认state_home只规范化可信HOME父目录，应用状态/session/文件链接检查保持严格；真实目录alias正向和应用子目录链接拒绝负向共3项测试，连同原品牌/Session/目录策略/失败checkpoint集共149 passed、1 Windows resource skipped（20.31秒）。未降低断言，原失败CI46866228360保留；待新提交对应完整CI复核，F008仍REVIEW_REQUIRED。

F008完整功能远端验收：d018d65c59e0ee0e73867c0c349d5b8fedc85dc0，[CI 46867842120](https://github.com/fuqiangwang123/MendTrace/actions/runs/46867842120)，16/16 jobs success；远端develop SHA已一致核验。全部子任务及完整功能门禁现为COMPLETED。

F003.6集中本地验收：扩大真实Docker28 passed（239.11秒）；审批边界1 passed（7.65秒），恢复blocked只读任务不批准待处理写入；最终镜像sha256:c8696631c49175d4d88fb46e45afb4ac0a02d275008f0ec1a962d015b2733869复核3 passed（39.05秒）。软件全量1217 passed、58 skipped（56项指定Docker已另验+2项Windows平台）、1 deselected（529.39秒）；新增审批用例在全量采集后独立补验。构建/Twine/分发通过（262项sdist/97项wheel），92个Python源码一致、wheel资源43 passed1 skipped（14.91秒）。Ruff/compileall/pip check/demo/工程门禁通过。专门代码与测试质量审查补强了损坏资源Profile/Operation错误及实际资源移除要求；未知读写/命令/验证不自动重放，原动作/文件/预算保留。完整功能远端CI尚待，不提前COMPLETED。

F003.6局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(recovery): fence confirmed read-only recovery with actual Docker and immutable action evidence。

F003.6本地提交6381f3bf763d336936d030945519d055075d7943，实际Docker后置联调已补验；F003完整门禁REVIEW_REQUIRED，等待完整远端CI，不复用早期foundation门禁冒充整体完成。

F003完整功能远端验收：80ae5446837a20e11233b5c145aa24fa30b7cc5c，[CI 46875569556](https://github.com/fuqiangwang123/MendTrace/actions/runs/46875569556)，16/16 jobs success；远端develop SHA已一致核验。全部子任务及完整功能门禁现为COMPLETED。

F009.1局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(eval): freeze run identities denominators and nullable reproducible metrics。

F009.2局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(eval): add eight pinned synthetic cases with licensed standard-patch admission。

F009.3局部测试/专门自审/安全检查已完成，准备本地Commit；完整功能远端门禁尚待验收。feat(eval): revalidate frozen admission from SQLite artifacts and immutable provenance。


## 定时恢复F009.4（2026-12-03）

已取得新的真实OS锁并保全上轮F009未提交文件；远端ac3c9a1的CI46879949730实际attempt2 success、16/16，原失败历史不改写。
Docker version/info/compose实际通过，Linux Engine可用。复用未提交runner及既有8题准入，不重建任务或标准答案。
软件41项通过，独立候选53 passed/2项Docker准入测试未在该软件轮启用；本轮另实际运行完整8题脚本Agent→Docker→独立Verifier，8/8 verified、16请求/24动作、0工具失败，逐题耗时合计150.11秒。
这是已知标准答案的公开合成协议验收，不是模型推理修复率；Token/费用仍null，未调用API。JSON/CSV重算及全部8份真实报告再验一致。
实际引擎指纹覆盖当前软件文件，含未使用的API factory草稿；脚本runner从未导入/调用该草稿，提交前只规范runner末尾空行，逻辑与实际执行相同；真实运行使用原指纹，不用后续提交SHA替代。
专门代码/测试质量自审、候选完整Ruff/工程门禁通过，源hash冻结、取消分母、异常脱敏、输出目录保护均有测试。F009完整功能门禁不提前完成。
本轮继续F009.5，而不以本地子任务提交为退出点；实际提交SHA写随后queue/checkpoint。来源许可和原始证据仅本地保留，不上传缓存或运行目录。


F009.5继续执行：新增mendtrace eval run/summary公共路由，默认且仅允许scripted，显式冻结准入、新输出及单题选择；summary只读重算原记录/报告，不初始化Docker或模型。
失败/阻塞/空分母退出1，输入/证据错误退出2，成功退出0。6项summary漂移/缺证据/投影测试及5项CLI测试通过；真实8题报告经命令summary再验，保持150.11秒原始测量与null usage，不声称实时模型效果。
实际命令发现sys.exit(main())收到dict会输出对象并退出1；改为成功返回None并新增真实python -m入口测试，保留异常退出与JSON断言，未降测试标准。Ruff导入/返回风格问题修复后重验。


F009.6继续执行：新增eval compare，两侧先复核原始行与独立报告，再复用RunSpec/compare_runs固定数据、准入、引擎、模型、脚本、预算、镜像和有序分母，仅允许none→单一增强变化。
软件36项通过，未运行任何真实P1增强或模型，不宣称Skills/RepoMap/Memory收益。比较输出包含两侧证据问题及公开合成局限；同样无增强的两个结果不能冒充消融。
完整F009仍需集中回归、独立故障集逐项映射、Docker测试接CI、完整审查与远端核验；本地子任务完成不会放行完整功能依赖。


## F009完整功能本地集中验收（2026-12-03）

本次连续恢复F009.4/.5/.6，实现提交0995c1a、2608992、1fc608f均为真实本地Conventional Commit。
完整软件回归1283 passed、62 skipped、1 deselected（446.66秒）；62项包含指定Docker默认未启用及Windows平台限制，不能计为通过。
scripts/verify.py已实际运行：首次重名模块收集失败，改为唯一test_eval_docker_smoke文件名；随后深层候选目录的临时路径导致17项工件失败（1266通过）。同样17项在项目短独立临时目录全部通过；最终全量用相同选择/断言及短私有TEMP/--basetemp全部通过。未改系统长路径、安全或测试断言，原失败与HTTP夹具stderr异常均保留，不声称Windows任意深度路径可用。
Ruff/compileall/pip check/工程门禁通过；独立六类故障与准入损坏集15 passed（83.46秒），不混入8题修复分母。新Docker CI smoke真实1 passed（41.62秒），含重新准入/独立修复/损坏报告降级，CI加上该门禁及准入测试。
实际8题已知答案脚本8/8 verified，报告复核与CLI summary一致；仅工程协议结果，Token/价格null，没有真实模型效果或P1收益声明。
构建先无隔离缺Hatchling而失败，使用既定1.27.0隔离构建后wheel/sdist、Twine、分发隐私通过；安装wheel首次缺本进程PATH的console入口，纠正仅进程PATH后101源码完全一致、资源43 passed/1 skipped，警告保留。未改全局环境或增装付费服务。
专门全功能代码/测试质量/安全审查与中文架构/源码/数据流/问题及面试问答已保存。本地验收通过，远端SHA/CI仍须核验；F009门禁保持REVIEW_REQUIRED。

F009源码c4c4bff已普通Push并核对远端，CI46993726923运行中（实际查询8成功0失败），不提前COMPLETED；在同一guard下开始无F009依赖的F010.1，真实F004/F005/F006门禁均完成。解析器复用本地草稿并加16项安全输入测试，通过Ruff，PyYAML6.0.4本机版本已核验并作为直接依赖固定；仅元数据协议本地验收，整个F010未完成。

F009完整功能远端验收：c4c4bff774d8e89239cbae82b2c7673bf99407f1，[CI46993726923](https://github.com/fuqiangwang123/MendTrace/actions/runs/46993726923)真实completed/success，16/16成功；远端SHA已核对，全部六子任务和功能门禁COMPLETED。此回执随下一个已验收本地子任务保存，不为回执将尚未验收F010历史提前Push。F010.2在同一guard继续，平台定时设置未修改。

F010.2：显式user/project登记来源发现复用原草稿为discovery模块；受限扫描256项，只返回限定来源元数据/完整文件hash，不暴露正文或自动执行。新read_bounded按打开前/文件描述符/读取后身份与常规文件/链接/大小复核，拒绝换包；真实硬链接、Windows junction及模拟错误描述符均拒绝。24项解析/发现测试通过，整个F010仍未验收，继续F010.3。

F010.3：元数据注册表复用发现结果；明确来源限定名、同源重名拒绝、跨来源同名不能静默解析，无限定名只有唯一候选才返回。关键词按精确词交集和限定名字典序稳定排序，长度/数量有界，只提示候选不自动加载正文。解析/发现/注册36项通过，继续显式加载子任务。

F010.4：新增显式skills list/show公共入口、按raw hash加载正文、按资源独立hash加载可选文件；注册表委托统一loader，不重复算法。41项解析/发现/命名/加载/真实CLI进程测试通过；正文版本或资源变化拒绝，越界/.env/.git拒绝，列举不会执行旁边script.py或注入正文。CLI成功0、选择错误2，源码与接口自审后继续预算/审计集成。此次复用既有草稿实现后执行专门行为测试，未伪造本子任务先行RED。

## F010.5：冻结选择、共享预算和SQLite审计

来源限定名加原文件hash通过canonical JSON生成skill-<sha256>引用；skills list公开reference_id，先把所选ID写入TaskSpec.skill_refs，再创建冻结任务。task run显式传--skill user:name@hash及--skill-user-root；不可运行时补改冻结输入。未选择不加载、不注入，路径不是权限凭据。
SkillContextProvider复用注册/加载器，对照handle.input_hash及全部skill_refs，正文与显示标签均脱敏，产生可被裁剪的user-role ContextAddition；模型仍走原Agent/BudgetedModelClient/ToolDispatcher。它不执行脚本，不扩展写入白名单或Plan权限。
SQLite短事务复核版本后写context.skill_loaded：限定来源、相对路径、原文件/正文/脱敏正文hash、冻结输入hash；不存原始正文。loaded不等于实际注入。Agent完成共享ContextAssembler组装后写context.assembled，明确保留/丢弃来源和估算tokens；其语义仅prepared request，不冒充模型已接收。审计写入失败阻止最终请求。新事件沿用既有TEXT事件表，不改DDL或历史migration checksum。
真实SQLite/worktree集成8项通过（26.08秒）；扩大上下文/预算故障/事件/CLI35项通过（54.46秒）。测试覆盖未选正文、预算丢弃、篡改、引用不符、DB失败0模型调用、恶意指导写保护路径被denied、正文和标签脱敏。标签合成canary先RED失败，再补标签脱敏，原失败保留。离线脚本模型不代表真实推理能力，也没有API费用。
手动调试可在provider.__call__核验输入hash、Agent._full_messages观察dropped_sources、ToolDispatcher权限判断和EventSink事务处设置断点。面试：为什么hash引用不能赋权？hash只冻结内容和可复现选择；授权仍由冻结任务/策略/审批决定。为什么分两种审计事件？加载只说明读取，预算可能丢弃，不能将加载计为注入。

F010.6实际固定8题无/有Skill各8/8，0差值；16请求/24动作分别保留，Token/费用null，仅已知答案脚本协议验收。两侧全部报告再次校验且增强组逐题SQLite来源/注入事件一致，未测真实模型收益。provider引用在任务准备前冻结，eval CLI明确根与hash，没有付费模型入口；冻结引用转发先RED后16项软件GREEN，插入后审计故障回滚也通过。继续完整F010集中验收，不提前功能COMPLETED。

## F010完整功能本地集中验收（2026-12-03）

六个子任务均已独立本地验收并实际提交：d9541b0、ce6fba5、76a3b0b、02a8492、a1017a7、6c7ab67。来源登记/名称/hash/只读资源/预算审计/对照均按真实实现复核，保留原MCP及chat路径。
官方scripts/verify.py --short-temp --demo真实通过：1337 passed、63 skipped、1 deselected（561.63秒），工程/Ruff/compileall/pip check/离线demo全部0。63项跳过包含默认不启用Docker及Windows平台限制，不算通过；本功能另真实运行8+8题Docker及新增Skill smoke1 passed41.70秒。HTTP故障夹具stderr诊断保留。
--short-temp是修复此前真实发现的Windows深路径测试工件问题：创建新的独立短TEMP并显式pytest basetemp，不改变检查项、断言或系统配置，不删除已有目录；独立测试证明父环境和已有用户标记未变，模型环境及PYTEST_ADDOPTS仍从子进程移除。默认模式兼容。旧F009深路径失败日志保留，不篡改成通过。
打包/Twine/分发边界通过；安装wheel109个Python源逐字节匹配，资源43 passed/1 skipped（14.66秒，原warning保留），新增安装后真实skills list/show/hash错误退出检查。仅向专用wheel环境补装缺失的固定PyYAML6.0.4，项目环境已存在，不重复安装全套依赖或调用模型API。
完整中文学习记录、代码/测试质量/安全审查完成，原许可证/来源保留；已核验Public origin/develop及六条待同步功能提交。尚需最终提交、完整待Push历史/公开快照敏感检查、普通Push、远端SHA及该SHA的CI；门禁保持REVIEW_REQUIRED，不能以本地通过提前宣称F010远端完成。

F010源码e34e818已普通Push并核对Public origin/develop，CI47001137686实际运行中、16 jobs中5 success/0 failure，仍REVIEW_REQUIRED。跨功能依赖未放行；F011只依赖已完成F002/F004/F005/F006，在同一guard开始.1。受限标准库语法解析与12项夹具测试先RED后GREEN，不执行源码，原byte hash/安全错误/编码/边界真实核验；缓存、地图、检索均尚未完成。

## F011.2：定义、import及静态提示模型

symbols.parse_python直接复用F011.1 parse_syntax，不再解析或执行源码。Symbol冻结kind/name/词法限定名/def行/结束行/装饰起始行；Import冻结import或from、module/name/as别名、相对层级及真实起止行。ParsedPython保留原字节hash、parser版本、三类不可变记录及parse_error，后续缓存无需存AST。
NodeVisitor维护名称与class/function栈，区分类、方法、async方法、顶层或嵌套函数。相同方法名保留A.same/B.same。Name Load集合仅作静态提示，不把Attribute或动态绑定猜测成完整调用图。总记录至多10000（测试可取更小界限），超限、递归或内存错误丢弃局部结果并记录安全类型，不让半份索引冒充完整文件。只读当前语法树，源码依然真源。
19项语法+符号测试先缺模块RED再GREEN（0.80秒）：夹具Outer行5—10、async方法7—10、嵌套8—9、装饰4/6；imports真实行1/2，另覆盖相对/星号/多import、中文名称/跨类同名/嵌套类、坏语法和记录超限无局部结果。未建数据库/查询或Map，没有产品模型/API调用。
面试：方法为何用最近词法容器分类？类内函数是method，函数内的函数仍function；这表达源码结构而不是运行时描述符/装饰器语义。为什么缓存存记录而非AST？结构记录可校验和版本化，AST是解析器内部对象，不能作为跨版本事实源。下一步必须把repo/revision/path/content hash/parser版本全部纳入派生缓存键，防止两个候选Worktree串数据。

F010完整功能远端验收：e34e8182a36710478e66aa5512c8a21f89345642，[CI47001137686](https://github.com/fuqiangwang123/MendTrace/actions/runs/47001137686)实际completed/success、16/16成功；远端develop SHA已一致核验。全部六子任务及功能门禁COMPLETED，F011尚仅.1/.2本地完成，继续.3；此真实回执随下一已验收本地提交保存，不提前Push未验收F011历史。

## F011.3：真实SQLite内容缓存与当前版本失效

在原迁移1—6之后追加7，四个派生表index_files/symbols/index_manifests/index_members；旧六组源码逐字节未改，v6升级测试另验证真实ledger checksum、任务、冻结输入及事件行原样保留。默认schema检查仍fail closed，未知DDL损坏不擅自DROP或改权威表。
IndexCache.refresh目前只接收调用方已经授权的Python原字节字典，不自行扫描或读取任意宿主路径。最多512文件/每文件1MiB/总32MiB，元数据4MiB上限；便携路径、敏感/隐藏排除和F002大小写布局校验先于SQL发布。实际Worktree读取、ignore、取消轮询和查询前版本再验仍属于F011.4，不能将低层缓存API当成读取授权。
缓存键为repo/revision/path/content_hash/parser_version五元组，ParsedPython仅存结构派生值与checksum，没有原始源码正文。同仓库同基线的两个任务可保留不同字节版本；task+input_hash的manifest选定当前路径/hash，members显式关联缓存。新增/修改创建新版本，删除/重命名移除旧成员，并只回收不再被任何当前任务引用的缓存；不会破坏另一候选。采用成员表而非SQLite JSON扩展，保持原支持平台。
命中省略解析，但仍原子发布经过验证的符号投影。UPSERT避免删除共享键时级联清掉其他候选成员；检查cached JSON checksum/类型/行界及symbols投影，损坏则从调用方新读字节重建。checksum用于发现缓存损坏，不冒充签名或源码授权。显式rebuild=True强制冷解析，其结果与冷建一致。
先短事务读取当前冻结hash和派生记录，事务外解析；最终短事务复核task input_hash/cancellation，再更新四表和孤儿回收。SQL插入失败整次回滚，取消或旧冻结输入不发布。没有源文件或外部工具副作用，原SQLite任务/事件保持。
扩大存储/任务/恢复/模型预算/语法测试181项通过（60.23秒），新增TEXT/BLOB损坏/v6冻结输入保存3项通过（6.20秒），显式重建1项通过（3.14秒）；独立候选重验覆盖本次最终修订。首次并发schema ledger测试仍只列1—6而真实DB已有7，保留失败并增强为精确1—7及22表，不删除旧checksum断言。一个错误测试文件名导致0 tests，已纠正且保留记录，不当作通过。
面试：为什么不能以repo+commit+path作为唯一键？两个候选Worktree在相同基线可有不同未提交内容，后写会污染先写任务；必须按当前清单选择各自content hash。为什么索引删除不直接按path全局删除？其他候选仍可能需要这个path/hash版本，应移除当前manifest成员后仅回收孤儿。为什么解析不放在写事务？避免长锁阻塞取消和其他任务，同时最终再验冻结输入防止过时发布。

F011.4接续验收：保留原运行全部实现与未提交成果，原先202项扩大回归及2项真实Docker证据保留；本轮核验查询/源读取/失效/CLI与工具41 passed（85.13秒）。修复读取中取消被StructuredTool归类普通异常的问题：IndexCancelled独立类型，native结果明确CANCELLED，持久动作cancelled、不发布index.queried、源码不变。专门审查确认当前hash/真实行号、原生实现与任务绑定、16KiB JSON完整性和默认不启用；未启用API工厂仍单独保留，不混入提交。当前为子任务局部验收，完整F011和远端CI仍待后续。

F011.5实现预算内RepoMap：每行保留真实路径/行号/源码hash及命中依据，标准估算器在完整JSON行边界裁剪；地图是派生定位提示，不是调用图或权限。显式index map命令及task run --repo-map-tokens（默认0不扫描）。Agent每次受控请求重新读取Map，复用ContextAssembler可丢弃的低优先级ContextAddition，不挤占任务事实、当前请求或输出预留。原有31项地图/预算/Skills测试通过77.89秒；新增自然语言匹配、完整候选与真实Docker另验。原有未提交model_factory.py保持排除。F011整体尚未远端验收。

F011.6固定检索对照：4份原始字节夹具、8个查询、16次真实受控分发（原grep与index_symbols各8）。覆盖顶层/限定方法/嵌套/async/import别名/语法错回退/装饰器/空结果；实际命中索引8/8、字面grep6/8（两项限定名与源码文本语义不同），索引JSON更大，不声称普遍召回、Token节约或真实模型修复提升。夹具SHA256=519a35e4e37201c39565aabbeb1ca31f08f8a5b2f598bf54337bc158c3ed494e；初次用Windows write_text导致预期LF hash与实际CRLF不同，保留失败并改用固定原字节，不改产品hash校验或断言。复用F009 EvaluationRunner与单变量repomap契约，通过冻结RepoMapEvaluationProvider参数走TaskController每请求刷新路径，避免评测复用编辑前旧地图；真实Docker及完整功能集中验收随后执行。

完整代码审查的链接替换加固：IndexSource._read的读取前后检查改用lstat，不跟随在授权解析后出现的叶节点链接；fstat身份/大小检查与发布前PathMapper复核继续保留。新增确定性链接替换测试要求open调用0次，原读取/变化/ignore/取消/描述符检查7 passed15.34秒。不是操作系统沙箱，协作RLock不能阻止不遵守协议的外部进程；仍保留Docker执行隔离，不能夸大绝对并发安全。前一候选验证与评测保留原源码指纹，最终验证改用包含加固的独立候选。


F011最终本地集中验收：最终加固候选全量1422 passed66 skipped1 deselected/837.34秒，六项官方verify门禁全部0；最终镜像同源8题无/有RepoMap各8/8，16报告复核，差值0，脚本协议不代表真实模型效果；安装wheel118源文件一致、资源43 passed1 skipped，构建/Twine/分发排除通过。原有未归属model_factory.py保留本地并排除候选。一个深路径单例Docker准入阻塞保留失败，短路径同代码复验1 passed58.54秒，原失败保留；尚未Push/远端CI，F011仍REVIEW_REQUIRED，不启动F012。


F011正式验收回执（2026-12-03）：源提交aa300dbeb1d454099faa783d3d5b04c34d829580已普通Push并核验origin/develop一致；[对应完整CI](https://github.com/fuqiangwang123/MendTrace/actions/runs/47045446518) completed/success16/16，涵盖三平台×Python3.10—3.13、Docker、打包、代码质量和工程门禁。唯一队列的6个F011子任务及功能门禁现为COMPLETED，保留真实子任务SHA与验证证据。F012七个子任务仍PENDING，本轮不启动，未改定时任务、不合并main。原有未跟踪mendtrace/evaluation/model_factory.py保留本地并排除所有提交/安装包。当前回执仅同步已验证状态，CI源码以aa300db为准，不创建重复任务或重跑功能开发；锁在本轮收尾时释放，实际关闭证据保存在本地运行记录。


## 2026-12-03：最终操作手册与人工验收准备

已新增[中文用户指南](docs/user-guide/00-START-HERE.md)、12例体验（10基础/2综合）与74子任务映射，独立夹具支持新目录恢复。未改正式74项/38依赖/业务完成状态。无真实模型请求；人工验收全部待本人。类型诊断139条未通过及审阅覆盖限制见docs/audit；工程测试、Git及精确CI以本轮TEST_VERIFICATION后续回执为准。main/Release未操作，专项压力不纳入当前个人原型验收。

本轮本地回执：公开快照1445 passed/67 skipped/1 deselected，wrapper全退出0；最终资源3 passed、49条CLI符合预期；25块PowerShell语法无误；打包/安装及敏感扫描通过。mypy139条仍未通过。新提交/Push/CI待提交后核实，不能与本地结果混写。

后续协议补查修复AUD-006：DeepSeek思考工具协议要求推理回传，受控隐私边界不持久化推理；新增显式MENDTRACE_THINKING_MODE=disabled，默认供应商请求不变。公开组合124 passed，SDK本地HTTP等33 passed；重新打包/静态通过，mypy仍139条。最终以兼容修正提交的精确CI为准，无真实API。

最终源码7167db4已push，[CI47090230041](https://github.com/fuqiangwang123/MendTrace/actions/runs/47090230041)16/16 success，代表Windows1451、Linux/macOS1453，Docker92，独立wheel43 passed/1 skipped。中文指南及人工环境准备完成；类型139条未通过，真实模型人工验收全部待本人，main/Release未操作。最终文档回执CI单独核验。
