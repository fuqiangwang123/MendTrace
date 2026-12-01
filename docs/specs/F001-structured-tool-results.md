# F001 结构化工具结果与参数校验

状态：F001.1—F001.5及完整功能门禁均COMPLETED；本地集中验收和远端CI已通过，证据见唯一任务队列。优先级：P0。旧编号：F02。前置依赖：工程初始化 G0。

## 1. 功能编号及名称

F001；第一个业务功能。规范工具输入、结果和错误，不新增 Agent Loop。

## 2. 功能需求

每次调用有稳定 ID、状态、错误码、预览、工件引用与耗时。参数在执行前校验，禁止字符串猜成功。保留原 Tool.execute 文本接口。


### 已批准的增量要求（2026-11-30）

补充PACK-F03/F04/F08：保留流式坏JSON/EOF解析错误；注册重名和Schema错误须可解释；MCP适配不得绕参数校验。校验失败实际执行为0，未知usage不属于本功能伪造字段。

公共开发、Git、安全和学习交付统一见 [workflow](../development/workflow.md)；逐条来源见 [需求映射](../development/requirement_mapping.md)。原第20–24节与上述补充均是验收要求；实施状态以唯一任务队列为准。

## 3. 实际工程问题

原工具返回普通文本，错误和输出混合；任务状态和验证无法据此可靠分类。结果契约是状态、策略、执行后端与报告的前置。

## 4. 用户使用场景

读取合法文件返回 ok；offset 类型错误返回 invalid_arguments 且未读文件；编辑未命中返回明确 error，而非成功写入。

## 5. 原项目已有实现

`../../mendtrace/tools/base.py` 的 Tool.execute/schema；同目录 read/write/edit/glob_tool/grep/bash/todo/agent；`../../mendtrace/agent.py` 的 _exec_tool 和线程池。

## 6. 当前实现不足

inspect.signature.bind 仅检查调用形状，未覆盖 Schema 值域；异常被转成文本；LLM 解析失败可能产生空参数，不能据此当合法调用。

## 7. 参考项目及具体源码

[Trae 工具基类](https://github.com/bytedance/trae-agent/blob/e839e559ac61bdd0e057c375dd1dee391fee797d/trae_agent/tools/base.py)：ToolExecResult、ToolResult、ToolExecutor.execute_tool_call，MIT。借鉴结果/分发分离，不复制其异步框架。固定源码证据在 `../development/reference_source_index.json`（TRAE_TOOLS）。

## 8. 技术选型及替代方案

dataclass+Enum+jsonschema Draft202012Validator；替代为全面 Pydantic 模型。库版本在工程环境解析并锁定，不在本阶段安装。

## 9. 推荐方案与理由

复用原 JSON Schema，注册时 check_schema，每调用 validate；禁用远程引用解析。内置工具增加结构化路径，兼容 execute 通过 renderer 返回文本，实际算法共用，避免重复实现。

## 10. 新增文件

未来 `../../mendtrace/runtime/contracts.py`、`validation.py`、`rendering.py`；对应 tests/unit/test_tool_results.py、test_tool_validation.py 归正式项目测试根。实现及学习说明见../development/F001-tool-results.md。

## 11. 修改原有文件

未来包内 tools/base.py、各工具实现、agent.py 的分发接入点；llm.py 的 ToolCall 增加兼容可选 parse_error，坏 JSON 不再默认为正常空参数。原参考仓库不改。

## 12. 核心类、函数及接口

Tool.execute_result(context, **kwargs)->ToolResult；validate_arguments(schema,args)->ValidatedArguments；render_tool_result(result)->str。底层操作提取为共用私有方法，避免 execute/execute_result 互相递归。默认 legacy adapter 只能返回 unknown，受控模式禁止其参与成功判定。

## 13. 主要数据结构

ToolResult：schema_version=1，task_id/action_id/tool_call_id/tool_name，status(ok/error/denied/timeout/cancelled/unknown)，error_code，summary，exit_code，stdout/stderr_preview，artifact_refs，truncated，captured_bytes/observed_bytes，duration_ms。后端相关字段允许 null，不能伪造 exit_code=0。共用定义见 `../target_architecture.md` 第7节。

## 14. 完整调用流程

工具注册检查 Schema→模型调用解析→拒绝 parse_error→Schema 校验→签名绑定→结构化操作→异常映射→序列化→文本 renderer→对应 tool message。F004 后插入策略/审批；F007 后操作由后端执行。

## 15. 与原模块关系

Agent 保留 messages 和 tool_call_id 对应；LLM 仍返回原 LLMResponse；Tools 保留名字/Schema；Context 接收稳定文本，结构化原结果另存任务层。on_tool 仍是展示，不是执行证明。

## 16. 新功能依赖

无业务功能前置。F002—F009 使用此契约；本功能纯逻辑和可信本地夹具可验收，不代表 Docker/策略已实现。

## 17. 实现步骤及独立子任务

1. F001.1 定义契约/错误码/JSON往返；2. F001.2 Schema注册/校验；3. F001.3 共用内置操作与文本兼容；4. F001.4 保留坏JSON标记；5. F001.5 Agent接入缝与单/多调用关联。Bash真实结构化进程结果在F007接入，不解析旧错误字符串补字段。

## 18. 异常与边界

测试缺参/多参/bool与int类型/负offset/未知工具/空参数/坏Schema/重复调用ID/不可序列化结果；内部 TypeError 归 tool_exception。合法可选参数可用实现默认值，不由validator偷偷修改输入。

## 19. 权限与安全

无效参数不能触发副作用。日志仅记录脱敏错误位置，不整份打印参数和环境。Schema外链拒绝。F001校验不等同路径授权，不能提前声称安全受控。

## 20. 单元测试

参数化正常/类型/枚举/范围/多参；所有结果状态往返；校验失败 spy 断言execute调用次数0；构造文本含 Error 的正常输出仍为ok，文本不含Error的实际失败仍为error。

## 21. 集成测试

脚本LLM调用真实可信临时文件工具，检查user/assistant/tool顺序、ID、结构化结果和renderer；单/多调用都不丢结果。

## 22. 回归测试

机械迁移后的原工具、编辑唯一匹配/EOL、异常、消息配对与LLM解析断言保留；不为通过测试删除旧接口。

## 23. 手动体验

实现后从正式根激活环境，运行 `python -m pytest tests/unit/test_tool_results.py tests/unit/test_tool_validation.py -q`；脚本演示依次调用合法读取、坏类型与未命中编辑。无真实API；test_tool_results.py及test_tool_validation.py均已存在并通过；统一Agent接入已实现，覆盖坏参数、单/多调用及旧接口回归。

## 24. 可执行验收标准

- F001-A1：非法参数实际执行次数为0。
- F001-A2：受控内置结果不通过文本猜状态，缺结果为unknown。
- F001-A3：结果JSON往返、调用ID对应与旧文本接口回归通过。
- F001-A4：坏JSON明确invalid_arguments，内部TypeError不误分类；测试日志无凭据。

## 25. 重要技术知识

JSON Schema、协议版本、异常分类、dataclass序列化、兼容接口与分发责任。

## 26. 技术面试价值

可解释为什么文本工具接口不足以支持恢复；如何在不重写Loop的情况下引入可验证结果，以及迁移为什么不能依赖Error前缀。
