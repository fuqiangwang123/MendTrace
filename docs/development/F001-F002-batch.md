# F001、F002完整开发与联合验收

2026-12-01：用户明确将F001剩余部分、F002全部作为本轮批次，要求完成后一起检查、测试、推送。
这取代本轮“一次一个子任务”的默认停止点，不更改长期定时任务频率或阶段七依赖。
复用feature-development、project-code-review Skills，当前执行者专门自审，不开其他模型或Agent。

## 实施设计（实现前保存）

1. F001.3：文件/搜索/Todo工具共用一个操作算法，显式返回结构化状态；execute继续统一渲染文本。
   Bash进程证据仍归F007，第三方/未改造工具默认unknown，不从文本猜成功。
2. F001.4：ToolCall保留兼容可选parse_error；坏JSON、EOF和非对象不能当合法空参数。
3. F001.5：Agent注册时检查Schema/重名，调用前拒绝解析/参数错误，保留ID对应、并行顺序、
   既有Hook/审批/Plan规则；新增结构化结果记录，不丢原messages文本兼容。
4. F002.1：冻结TaskSpec，版本/完整Commit/相对范围/Profile ID/Issue快照与输入hash；不接收命令或挂载配置。
5. F002.2：只读源检查，默认拒绝dirty；明确忽略时只导入Commit。拒绝链接/submodule/大小写冲突/越界/保护交叠。
6. F002.3：可信Git argv与隔离配置，在应用管理区建立无hardlink的独立缓存、detached Worktree；
   不checkout/commit/push源仓库，不把Worktree当安全执行沙箱，不导入源hooks/config执行策略。
7. F002.4：完整可应用patch（含允许新文件）与SHA；拒绝越界/保护路径/二进制。
   增量编辑先检查所有预期hash/旧内容，CRLF保留、混合EOL/二进制拒绝；冲突不覆盖用户修改。
8. F002.5：owner/root/缓存/基线清单、保留工件及保守清理；仅删除经过真实归属核验的本任务资源。
   CLI task validate/create及inspect/export/cleanup作为对应入口；chat参数语义继续保留。

按随后确认的三级机制执行：每个子任务局部测试、审查及本地Commit；F001全部子任务完成后集中回归、
审查和Push，远端CI通过才放行F002。F002再按相同机制集中验收，不把本地完成当远端功能完成。
COMPLETED只在真实远端CI通过后记录；不伪造子任务SHA或提前放行F003。
SQLite任务真源、统一策略和Docker后端依次归F003/F004/F007；此批次不声称具备容器隔离或真实修复率。

## 验收方法

单元：结果/Schema/显式状态/坏JSON/内部异常/重复ID/TaskSpec规范和hash。
集成：脚本LLM+真实临时文件，Git临时仓库两个Commit/两个任务、源dirty字节不变、patch真实apply一致，
新增/删除/CRLF/保护/二进制/符号链接/归属篡改/失败清理/并发编辑的负例。
回归：完整原测试，Ruff/compileall/pip check/工程门禁、wheel安装及三OS四Python远端CI。
测试不调用付费API，不把Mock安全测试冒充容器验收。最终中文学习和实测结果在完成后补齐。
