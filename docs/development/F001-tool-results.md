# F001：结构化工具结果与参数校验源码学习

> 分模块历史实现记录：数值绑定文中原提交；当前集成验证见[工程验证](../audit/TEST_VERIFICATION.md)。历史 main 状态不表示当前远端状态。

## 背景与实际边界

旧Tool.execute返回文本：正文出现Error并不证明读取失败，未抛异常也不证明编辑成功。
F001保留同步Agent Loop、原消息协议和工具算法，增加结果事实及调用前验证；不新增推理框架。
细分契约和Schema知识见F001.1-result-contract.md、F001.2-validation.md。
本次接入文件、搜索、Todo工具；Bash、AgentTool和未改造MCP的正常文本结果仍标unknown，
不解析文本伪造进程exit_code，真实Bash进程证据属于F007。当前chat不是受控task沙箱。

## 输入输出与调用链

ToolCall输入id/name/arguments，可附parse_error和原始raw_arguments；解析异常不能作为合法空参数。
注册SchemaRegistry固定Schema快照与Python签名，拒绝重名和坏Schema。调用前检查JSON形状/类型/范围/签名，
无效参数不执行操作，也不先运行PreHook；通过后沿用Hook、Plan和审批检查，拒绝结果显式denied。
StructuredTool._operate是共享算法，只在真实成功/失败分支创建OperationOutcome，execute通过统一renderer返回文本，
execute_result验证参数并转换成带调用身份的ToolResult。context作为位置参数，避免与工具名为context的参数冲突。
消息仍按user→assistant tool_calls→tool消息组织；并行结果按输入调用顺序写入，tool_results按ID索引事实。

```mermaid
flowchart LR
    A[模型流式参数] --> B[ToolCall与解析错误标记]
    B --> C[Schema及签名验证]
    C --> D[原Hook与审批/Plan]
    D --> E[共享操作算法]
    E --> F[显式ToolResult]
    F --> G[文本renderer与tool消息]
```

## 核心文件与数据流

- runtime/contracts.py：ToolResult/ArtifactRef及枚举；未知过程字段保留null。
- runtime/validation.py：注册Schema、内部引用及离线参数校验；外部资源获取禁用。
- tools/base.py：OperationOutcome、StructuredTool、legacy unknown adapter；执行前先验证身份，防止写完才发现结果ID非法。
- tools/read/write/edit/glob_tool/grep/todo.py：原算法共用，显式失败分支；原编辑EOL、唯一匹配和Checkpoint保留。
- llm.py：坏JSON、EOF、非对象、非有限数和重复键保留parse_error；消息保留原始参数字符串。
- agent.py：校验、原权限链、单/多调用关联、重复ID防重放、结果身份/可序列化检查及内部异常分类。
- mcp.py：进程退出有稳定错误码，Agent可保留“server exited”类别，不直接泄露外部异常正文。

实际例子：读取内容“Error is data”→OK；edit未命中→ERROR；offset=True→INVALID_ARGUMENTS且读操作0次。
未知工具与内部TypeError不同；内部异常不回显可能含秘密的参数/异常原文。未改造工具返回“success”仍UNKNOWN。
重复调用ID在执行前拒绝；恢复历史中的旧ID也不能重新执行。工具返回错误ID或不可序列化结果被安全映射成错误。

## 设计取舍与Python知识

dataclass frozen阻止意外字段赋值，Enum限定状态，Protocol让结构化结果和操作结果共享文本渲染接口。
JSON Schema负责值域，inspect.signature负责调用形状；Python bool是int子类，但Schema整数拒绝True。
默认参数由Python函数承担，validator不偷偷修改输入。身份元数据先校验，文本不参与成功判定。
线程池保留原cwd合并顺序；结果映射和调用ID认领用Lock保护，不声称提供SQLite事务或外部动作exactly-once。

## 验证、调试与实际问题

新增test_structured_tools、test_tool_parsing、test_structured_dispatch覆盖真实临时文件和脚本模型。
保留原test_tools/test_core/test_hooks/test_plan_mode/test_mcp/test_litellm断言；本地子任务执行局部验收，
完整功能集中回归、打包与远端CI在PROGRESS及正式任务门禁记录，不在实现前预填成功。
Docker、SQLite任务持久化和真实模型效果不是F001验收项，尚不声称已实现；所有本次测试离线、不调用付费API。
断点：LLM._drain、Agent._prepare_call/_exec_tool_result、StructuredTool.execute_result、EditFileTool._operate。
体验命令：python -m pytest tests/unit/test_structured_tools.py tests/unit/test_tool_parsing.py tests/unit/test_structured_dispatch.py -q。
真实修复：迁移最初让直接Todo.execute抛Schema错误，恢复原直接文本语义；MCP退出异常丢失类别，增加稳定code；
补上非法身份先于写入、重复历史ID及返回结果ID校验。没有删测试或降低断言。
