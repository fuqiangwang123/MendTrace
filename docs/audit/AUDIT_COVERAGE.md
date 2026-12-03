# 本轮审计覆盖（2026-12-03，人工体验准备）

本记录补充上一轮AUDIT_REPORT，目录清点、类型扫描、人工风险路径审阅、实际动态验证分别记账，不声称第三方认证或全源码逐行形式证明。

## 文档覆盖

本轮读取并核对AGENTS、PROGRESS、PLANS、README、CONTRIBUTING、workflow、唯一task_index、system-acceptance、verification记录、architecture/target_architecture相关控制链、final_feature_matrix、ADR0007–0009及上轮五份audit报告；模型/CLI/Skills/Memory/索引/评测开发笔记按实际操作入口补查。12规格的既有验收审阅沿用上一轮，74项从真实queue提取，未把历史“未实现”当当前状态。发现final_feature_matrix入口仍把设计时点当当前，已补历史标注和当前入口。

长篇规格/历史附录未在本轮全部重新逐行校对。新用户指南以实际源码、CLI help与可执行离线实验为事实依据；不能宣称所有历史文档每句话均已改成现时态。

## 源码覆盖层次

公开tracked包124个Python文件均通过AST结构清点与mypy --check-untyped-defs扫描；本地清单source-inventory.json记录hash/行数/定义数。这是结构覆盖，不等于每行人工审计。未跟踪model_factory.py保留且不算公开产品接口。

| 模块 | 本轮补查路径与结论 | 动态证据 |
|---|---|---|
| CLI/配置/模型 | cli、repair_cli、tasks/run_cli、config、llm、models/single/protocol/retry/client：chat与task分开，API必须显式选择，受控次数/输出/超时受约束；DeepSeek兼容条件具备，真实接入待本人 | CLI help、隔离配置/Mock流式及故障测试；无真实请求 |
| Agent/上下文 | agent、contextual/assembly/facts、runtime/budget：成对工具消息、必需事实与可选材料区分；摘要/重试共用预算 | 既有预算/上下文回归与本轮脚本闭环 |
| 任务/Git | tasks/spec/store/controller/lifecycle/recovery/read_recovery、repository/workspace/git/patch：固定输入、租约、unknown写不重放；终态不重开 | init、重复run、取消/inspect、源不变、候选测试 |
| 策略/工具 | dispatcher、operations、approvals、paths、extensions/hooks、worker：参数/路径/审批先于副作用；受控MCP/Hooks能力不等于默认run装配 | 有/无精确审批对照；负向既有测试 |
| Docker/验证 | execution/profiles/inspection/docker、verification/contracts/integrity/verifier：只读根、无网络、固定镜像、独立基线与候选；缺环境不回退宿主 | 本轮真实容器单/多文件脚本链与CI指定Docker门禁 |
| 工件/评测 | evidence/events/artifacts/report、evaluation/admission/results/runner/cli：hash工件、冻结分母、坏报告降级；eval仅scripted | export、已有8题历史证据与本轮回归；未重复运行完整8题 |
| Skills/索引/Memory | skills/context/discovery/frontmatter/registry、indexing/python_ast/symbols/query/repomap、memory/retrieval/sources/context/store：外部材料无授权能力；hash、当前源码、版本/TTL与人工确认限制 | 显式Skills、索引命令、Memory确认前后/禁用、各自脚本注入 |
| 上游保留功能 | Session/Checkpoint/MCP/Hooks/Subagent沿用上轮审查和既有测试，本轮未改变核心实现 | 完整离线回归；不声称外部服务或多模型协作效果 |

## 尚未消除的限制

完整类型诊断未通过：公开124文件139条，涉及43文件。缺失stubs/可选依赖、集合推导、归一化dataclass字段、duck typing接口及Optional收窄等混合，不能一律当运行缺陷或一律当误报。没有以Any/type ignore掩盖，也没有为文档任务大规模改内核。

未进行真实模型连接、实际模型修复效果、真实断电/磁盘满、专项压力或恶意Python绝对隔离证明。当前个人使用/学习原型不要求专项压力，不降低既有SQLite锁等待和容器资源契约。真实API、人工验收与发布决定留给本人。

追加审阅：DeepSeek当前默认思考协议与推理剥离冲突已作为AUD-006记录，补最小显式disabled参数，chat/run/SingleAttemptModel/配置接线与Mock及SDK本地HTTP验证，未开放推理持久化或额外执行权限。原全量证据早于此修正，最终跨平台全量结果以新提交CI为准。
