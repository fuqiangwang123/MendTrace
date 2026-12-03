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
