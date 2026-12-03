# F011 Python索引：增量实现记录

## F011.1：语法夹具与受限解析

已检查原glob/grep/read以及本地indexing-draft；正式产品此前没有indexing包。复用草稿中的标准库ast/tokenize/字节hash思路，先实现parse_syntax和PythonSyntax，不把后续符号/SQLite/权限/地图或效果声明塞入本子任务。
parse_syntax只接受最多1MiB原字节，先计算SHA256，再按PEP263/UTF8 BOM检测编码，ast.parse只生成语法树，不import/exec源模块。固定安全filename，异常只记录类型，不保存可能包含源码/私有路径的异常消息。Python主次版本组成parser_version，后续缓存必须含此字段。PythonSyntax冻结外层字段；内部AST供后续只读派生，不能当作源事实或权限凭据。
12项单元测试先缺模块RED，后全部GREEN（0.27秒）：带类/嵌套/async/装饰器/import的本地文本夹具有真实行7，末尾raise永远不执行；坏语法/未知编码/非法字节/NUL保留原hash且无树；Latin1/UTF8/BOM独立原字节身份；带文件写入调用的源码只解析不执行；大小和类型限制明确拒绝。
本步骤不读取用户仓库文件、不建DB或调用模型；实际源码授权与当前任务hash复核、增删改/候选隔离、排序、Map预算、grep对照仍待后续子任务。没有声称具备动态调用图或提升召回。
调试断点：parse_syntax的detect_encoding、ast.parse、异常分支。面试：为什么原字节hash不能由解码文本替代？不同编码/BOM/换行会改变实际文件身份，缓存必须对应真正版本。为什么ast.parse安全边界仍有限？它不执行源码，但不是操作系统资源沙箱，读取权限与资源限制由外层控制。
