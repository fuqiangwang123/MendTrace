# F011 Python AST、符号检索与RepoMap

状态：已完成实现与集中验收；2026-12-03源码aa300db对应远端CI成功16/16，正式证据以唯一任务队列和F011学习记录为准。优先级：P1。旧编号：F11。前置依赖：F002、F004、F005、F006。

## 1. 功能编号及名称

F011。Python定义/import派生索引、符号定位和预算内仓库地图。

## 2. 功能需求

定位函数/类/方法和行号，增量更新变更文件；RepoMap有token限额；语法解析失败可退回grep，不声称精确动态调用图。


### 已批准的增量要求（2026-11-30）

补充PACK-F10：ignore与敏感排除、文件大小/数量/top-k、取消、真实行号片段/命中依据；解析失败回退文本，引用只是静态提示非完整LSP/调用图。新增/编辑/重命名/删除正确失效，读取前重新核对版本与授权；不默认embedding或向量服务。

公共开发、Git和安全要求见 [workflow](../development/workflow.md)；逐条来源见 [需求映射](../development/requirement_mapping.md)。原第20–24节与上述补充均是验收要求；实现状态以任务索引和当前代码为准。

## 3. 实际工程问题

多文件定位重复读耗预算；缓存不失效会引用旧行号；直接把全仓摘要放模型会挤掉任务事实。

## 4. 用户使用场景

根据报错符号找到定义与import，地图提示候选文件；最终结论仍read_file核实，编辑后索引更新。

## 5. 原项目已有实现

`../../mendtrace/tools/glob_tool.py`、grep.py、read.py提供文本定位；无原生Python结构索引或RepoMap。

## 6. 当前实现不足

grep无法区分定义/引用，缺少增量缓存和预算地图；但不是所有问题都需要AST，应保留文本基线。

## 7. 参考项目及具体源码

[aider repomap.py](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/repomap.py)：RepoMap.get_repo_map/get_ranked_tags/get_tags和缓存，Apache-2.0。借鉴结构和预算，不复制代码、tree-sitter/PageRank或声称向量检索。

## 8. 技术选型及替代方案

标准库ast+SQLite派生表；替代tree-sitter、向量库、全语言索引服务。当前Python单语言足够，可避免模型下载和新基础设施。

## 9. 推荐方案与理由

文件content hash+parser版本+repo/revision作为缓存键；名称命中、相关路径、import关系简单确定性排序。派生索引可清空重建，不成为源码事实源。同一Commit下两个任务候选内容不同，缓存需允许多个content hash版本；每次查询以当前任务文件清单/hash选择记录，不能仅按repo+Commit+path读取最后写入者的结果。

## 10. 新增文件

未来 `../../mendtrace/indexing/python_ast.py`、symbols.py、cache.py、repomap.py；tests/unit/test_python_index.py、tests/integration/test_index_invalidation.py。

## 11. 修改原有文件

未来storage增index_files/symbols迁移；repair_cli增加index build/symbols/map；ContextAssembler接地图；工具注册按受控权限暴露只读查询。

## 12. 核心类、函数及接口

index_repository(snapshot)->IndexSummary；find_symbols(query,scope)->list[SymbolHit]；build_repo_map(query,token_budget)->RepoMap；invalidate_changed_files。扫描源码通过统一只读访问界面，不导入目标Python模块。

## 13. 主要数据结构

IndexFile(repository_id,revision,path,content_hash,parser_version,parse_error)；SymbolHit(kind,name,qualified_name,start/end_line,imports,source_hash)；RepoMap(text,estimated_tokens,included_paths,truncated)。

## 14. 完整调用流程

F002固定快照→F004过滤→内容hash比较→ast.parse→提取定义/import→事务更新派生表→按query排序→F006预算裁剪→地图/命中引用→原read工具核实。删除文件同步删除索引。

## 15. 与原模块关系

保留glob/grep/read；Map只提供定位上下文，不替代Agent推理或测试。LLM不能让索引器执行import；Context可丢地图而不能丢授权。

## 16. 新功能依赖

F002身份/版本、F004范围、F005证据、F006预算；数据库服务经传递依赖获得。单纯AST解析可独立；收益对照在F009后。

## 17. 实现步骤及独立子任务

F011.1解析夹具；.2定义/import模型；.3hash缓存和删除；.4符号查询/排序；.5预算Map；.6grep对照。第一版不建精确调用图、向量索引或跨语言解析。

## 18. 异常与边界

新语法/编码错误/超大文件/语法不完整记录parse_error，回退文本；异步、嵌套、同名和装饰定义正确记录，不做运行时动态绑定推断。缓存损坏可重建。

## 19. 权限与安全

不执行目标模块或setup脚本；隐藏env/受限文件；链接与范围校验同F004，索引不能绕工具边界读取个人目录。源码索引默认本地。

## 20. 单元测试

类/方法/嵌套/async/装饰器/import/别名/语法错；排序稳定、预算裁剪、内容同hash命中、parser版本改变失效。

## 21. 集成测试

新增/编辑/删除文件后hash和行号更新；同仓库不同Worktree版本缓存不串；受限路径不进入索引；损坏表重建后与冷建一致。

## 22. 回归测试

关闭Map仍可grep/read修复；原搜索输出不被索引依赖取代；不声称AST召回必优于grep。

## 23. 手动体验

实现后 `mendtrace index build <task-id>`、`mendtrace index symbols <task-id> --query <符号>`、`mendtrace index map <task-id> --query <问题>`；改夹具再构建核对行号。当前已实现，命令需提供已有task-id、--database和--managed-root，验收状态见唯一队列。

## 24. 可执行验收标准

- F011-A1：每命中带存在的路径/行号/源码hash，动态关系不夸大。
- F011-A2：新增/修改/删除和parser变更正确失效，缓存可重建。
- F011-A3：地图不超分配预算，越界源码不可索引。
- F011-A4：grep基线保留，固定任务对照可复核；无数据不声称提升。

## 25. 重要技术知识

AST、符号、限定名、缓存失效、派生数据、检索排序和Token裁剪。

## 26. 设计取舍与解释

能比较grep、AST、tree-sitter和向量检索，解释为何先做单语言轻量索引及其动态分析局限。
