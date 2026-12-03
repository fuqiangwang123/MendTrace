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
