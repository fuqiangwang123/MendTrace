# F011 Python索引：增量实现记录

## F011.1：语法夹具与受限解析

已检查原glob/grep/read以及本地indexing-draft；正式产品此前没有indexing包。复用草稿中的标准库ast/tokenize/字节hash思路，先实现parse_syntax和PythonSyntax，不把后续符号/SQLite/权限/地图或效果声明塞入本子任务。
parse_syntax只接受最多1MiB原字节，先计算SHA256，再按PEP263/UTF8 BOM检测编码，ast.parse只生成语法树，不import/exec源模块。固定安全filename，异常只记录类型，不保存可能包含源码/私有路径的异常消息。Python主次版本组成parser_version，后续缓存必须含此字段。PythonSyntax冻结外层字段；内部AST供后续只读派生，不能当作源事实或权限凭据。
12项单元测试先缺模块RED，后全部GREEN（0.27秒）：带类/嵌套/async/装饰器/import的本地文本夹具有真实行7，末尾raise永远不执行；坏语法/未知编码/非法字节/NUL保留原hash且无树；Latin1/UTF8/BOM独立原字节身份；带文件写入调用的源码只解析不执行；大小和类型限制明确拒绝。
本步骤不读取用户仓库文件、不建DB或调用模型；实际源码授权与当前任务hash复核、增删改/候选隔离、排序、Map预算、grep对照仍待后续子任务。没有声称具备动态调用图或提升召回。
调试断点：parse_syntax的detect_encoding、ast.parse、异常分支。面试：为什么原字节hash不能由解码文本替代？不同编码/BOM/换行会改变实际文件身份，缓存必须对应真正版本。为什么ast.parse安全边界仍有限？它不执行源码，但不是操作系统资源沙箱，读取权限与资源限制由外层控制。

## F011.2：定义、import及静态提示模型

symbols.parse_python直接复用F011.1 parse_syntax，不再解析或执行源码。Symbol冻结kind/name/词法限定名/def行/结束行/装饰起始行；Import冻结import或from、module/name/as别名、相对层级及真实起止行。ParsedPython保留原字节hash、parser版本、三类不可变记录及parse_error，后续缓存无需存AST。
NodeVisitor维护名称与class/function栈，区分类、方法、async方法、顶层或嵌套函数。相同方法名保留A.same/B.same。Name Load集合仅作静态提示，不把Attribute或动态绑定猜测成完整调用图。总记录至多10000（测试可取更小界限），超限、递归或内存错误丢弃局部结果并记录安全类型，不让半份索引冒充完整文件。只读当前语法树，源码依然真源。
19项语法+符号测试先缺模块RED再GREEN（0.80秒）：夹具Outer行5—10、async方法7—10、嵌套8—9、装饰4/6；imports真实行1/2，另覆盖相对/星号/多import、中文名称/跨类同名/嵌套类、坏语法和记录超限无局部结果。未建数据库/查询或Map，没有产品模型/API调用。
面试：方法为何用最近词法容器分类？类内函数是method，函数内的函数仍function；这表达源码结构而不是运行时描述符/装饰器语义。为什么缓存存记录而非AST？结构记录可校验和版本化，AST是解析器内部对象，不能作为跨版本事实源。下一步必须把repo/revision/path/content hash/parser版本全部纳入派生缓存键，防止两个候选Worktree串数据。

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


## F011.4—F011.6：架构、调用链与学习说明

目标是从真实的当前候选源码定位Python定义/import，减少重复人工查找；索引是可重建的派生数据，SQLite任务事实与真实源码仍分别是状态和内容真源。使用Python标准库ast/tokenize、现有SQLite事务、PathMapper和同步Agent Loop，没有引入embedding、向量库、tree-sitter、后台扫描或额外模型调用。本文实现独立编写，保留上游工具与许可证，不将参考Aider的设计思路写成复制的实现或精确调用图。

输入为已冻结task_id、受管Worktree、scope、最多256字符查询，以及top_k或0—8192的地图预算。IndexSource.collect通过TaskStore.spec、verify_handle和PathMapper检查身份/范围，排除Git ignore、敏感文件、链接和超限文件；读取描述符前后检查文件身份，至多512文件、每文件1MiB、总32MiB。IndexCache.refresh按当前清单和内容hash选择派生记录；IndexService.find进行名称/词法限定名/import/路径的确定性排序，缓存错误位置最多冷重建一次，返回真实行号、内容hash和脱敏片段。发布前reader.revalidate再次核验，修改、取消或输入版本改变都不能发布旧结果。

例如源码第4行是A.target，查询A.target返回方法的词法限定名及第4行；字面grep搜A.target可以不命中，因为文件里实际写的是class A和def target。两者语义不同，应按问题选择，不能据这个夹具宣称AST普遍优于grep。源码无效时命中标为text_fallback并带parse_error，不假造符号。缓存内没有原始源码正文；content hash发现内容变化而不是给代码签发信任证明。

调用链：CLI index symbols → 加载已登记任务/受管Workspace → IndexService.find → IndexSource/IndexCache → 实际源码定位 → 脱敏、有界JSON。受控Agent的index_symbols走ToolDispatcher、固定服务实例与相同store/handle绑定，写入真实动作和index.queried审计；工具不能指定任意宿主根目录，默认不注册。工具16KiB上限以删除完整命中行裁剪，不截坏JSON；服务查询32KiB上限独立保留。IndexCancelled使读取中取消持久化为cancelled，既不当作普通失败也不发布成功查询事件。

RepoMap调用链：显式task run --repo-map-tokens → TaskController → RepoMapContextProvider → 每次Agent._full_messages重新build_repo_map → ContextAddition → ContextAssembler。每行JSON保留path、start/end_line、source_hash、kind、qualified_name及match_basis，使用现有estimate_tokens逐行控制预算；可跳过过长行，truncated明确记录。它最多基于top20匹配提示，不是全仓库完整清单。没有匹配时可以返回空图。单独地图预算不等于整个请求预算，ContextAssembler还要核算system、SQLite事实、当前请求、工具schema和输出预留；低优先级地图可整体被丢弃。源码内容是untrusted optional context，不能增加写权限、替代独立验证或运行其中的代码。

Python知识：冻结dataclass表达结果记录，MappingProxyType避免意外修改输入快照；RLock允许分发器和只读服务组合调用同一线程锁，但不等于跨进程文件锁；SQLite短事务负责派生表原子发布，不在写事务里长时间解析；原字节hash不能由通用文本读写替代，Windows换行转换会改变内容身份。缓存的parser_version含Python版本，跨版本应重新派生。

手动体验（路径均为已创建的本地任务状态，不上传证据）：
```powershell
.venv/Scripts/python.exe -m mendtrace index build <task-id> --database <facts.sqlite> --managed-root <tasks>
.venv/Scripts/python.exe -m mendtrace index symbols <task-id> --database <facts.sqlite> --managed-root <tasks> --query A.target --top-k 5
.venv/Scripts/python.exe -m mendtrace index map <task-id> --database <facts.sqlite> --managed-root <tasks> --query target --token-budget 512
.venv/Scripts/python.exe -m pytest tests/integration/test_index_comparison.py -q -s
```
编辑源码后重复查询，核对行号/hash改变；删文件后不再命中。调试断点设在IndexSource._state/_read/revalidate、IndexCache.refresh、IndexService.find、build_repo_map和Agent._full_messages。不要直接编辑托管manifest或将本地SQLite/证据推送Public仓库。

面试参考：
1. 为什么缓存要含content_hash而不只有commit？同一基线的不同候选修改不同，按当前任务manifest选择内容版本才能防止互相污染。
2. 为什么还有grep？AST会遇到不完整源码或查找非定义文本，grep是保留的实际工具和降级基线；文本命中也不是动态调用事实。
3. 怎样保证地图不挤掉授权事实？独立上限先裁剪地图，整个请求再由原ContextAssembler统一预算，优先丢可选上下文，SQLite权威事实和当前请求不得被地图替换。
4. 如何验证安全？使用真实Git/SQLite夹具做越界、链接、ignore、取消、替换文件、敏感片段、坏缓存与候选隔离测试，另做真实Linux容器和独立Verifier；测试通过不等于绝对安全。
5. 评测能说明什么？固定8查询验证已知位置和保留grep路径；F009脚本包含标准答案，Docker对照只证明来源、预算、动作和独立验收协议可运行。Token/费用未知保持null，不用于宣称真实模型能力或商业费用节约。

集中审查另修复增强标签与实际provider不一致的问题：EvaluationRunner在创建试验输出之前核对kind，不能把RepoMap标记为Skills来制造错误的单变量对照。保留原有合法provider与默认无增强模式。

完整代码审查的链接替换加固：IndexSource._read的读取前后检查改用lstat，不跟随在授权解析后出现的叶节点链接；fstat身份/大小检查与发布前PathMapper复核继续保留。新增确定性链接替换测试要求open调用0次，原读取/变化/ignore/取消/描述符检查7 passed15.34秒。不是操作系统沙箱，协作RLock不能阻止不遵守协议的外部进程；仍保留Docker执行隔离，不能夸大绝对并发安全。前一候选验证与评测保留原源码指纹，最终验证改用包含加固的独立候选。


## F011完整功能集中验收（2026-12-03）

六个子任务本地真实提交：832f467、8cac5fa、e7c7c63、17600a0、fcc7aee、f900ec5；完整功能源提交还包含上述取消/标签/链接审查修复和学习文档，不创建第75个队列任务。F012本轮不开发。

包含最终lstat加固的独立候选实际执行scripts/verify.py --short-temp --demo：1422 passed、66 skipped、1 deselected（837.34秒）；工程检查/Ruff/compileall/pip check/离线demo全部退出0。默认跳过Docker、平台不适用和live排除均不算通过。验证针对拟提交源码，保留原有未归属model_factory.py在工作区，候选和安装包均不包含该文件。修复前的重复全量测试在修复后被主动取消，保留部分日志，不记为通过。

最终镜像sha256:65f5b136db868bfb3817667c6718cb47fb275b033b2fa139a5ea69e4fb0caab6；wheel SHA256 f1729cad2945e50e0e6938113ce5ca80e09abaf43a19acfb06317584f916654c。独立sdist/wheel构建、Twine、分发私有目录排除通过；安装wheel118个Python文件逐字节匹配，资源43 passed、1 skipped（14.96秒），原有warning保留；安装后index map帮助命令可用。

同一最终源码指纹、8题新准入、镜像、预算、脚本答案及有序分母下，无地图8/8、有地图8/8；各16模型协议请求、24动作、0工具失败，16份报告独立复核无问题，差值0。逐题耗时合计179.56秒与177.563秒，是本次环境观测，不作性能提升声明；脚本已知标准答案，不测真实模型自主修复能力。prompt/completion tokens与cost_usd均为null，没有调用付费模型或补0。固定8查询grep/索引对照另保留，字面语义不同不能作为一般召回率结论。

最终镜像CLI三种显式模式的3项容器检查通过；较深候选目录中的单例评测准入发生ModuleNotFoundError: src.app，基线如实blocked，未缩减分母或伪造成功。保留失败记录，已以完全相同的候选运行源码和断言、短夹具位置复验：1 passed、1 warning（58.54秒），断言未改。Windows路径深度仍需按实际工件布局验证，不修改系统长路径设置。

完整代码/测试质量/安全审查已记录，敏感信息初筛覆盖6条未推送提交及干净公开快照、无命中；最终文档与Git差异仍须提交前复核。当前仅本地完整功能验收收尾，正常Push develop及对应SHA远端CI通过后才可标记F011 COMPLETED；不自动合并main。


## 正式验收与停止点

2026-12-03，最终源提交`aa300dbeb1d454099faa783d3d5b04c34d829580`已普通Push至用户确认的Public origin/develop，远端SHA真实一致。[完整CI](https://github.com/fuqiangwang123/MendTrace/actions/runs/47045446518)已completed/success，16/16全部成功：Linux/macOS/Windows与Python3.10—3.13、真实Linux Docker、打包安装、质量和工程检查。此前等待CI的阶段记录按原始事实保留，本回执确认F011-A1真实位置与hash、A2缓存/失效、A3授权与预算、A4保留grep/固定对照全部完成验收。

本轮按用户要求到F011结束，F012保持待开发。未操作桌面定时任务，未改main、远端历史或可见性；未购买额度、调用额外付费模型或修改系统设置。原有未跟踪工厂草稿仍本地保留，不把未知修改混入Public提交。后续只读查看和学习本文不会重新触发F001开发。最终回执提交SHA在真实提交后写入本地checkpoint，不造自引用。
