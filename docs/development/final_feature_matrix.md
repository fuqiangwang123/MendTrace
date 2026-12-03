# MendTrace 最终功能矩阵（阶段七权威范围）

设计日期：2026-11-29；状态说明更新：2026-12-03。以下“未实现/待验”表保留设计时点的差距，不是当前状态。F001—F012现已实现，工程验收以[唯一任务队列](task_index.md)为准，真实用户验收见[操作手册](../user-guide/00-START-HERE.md)。 下方阶段六原文和74项候选逐项表完整保留；其中F01—F17是历史编号，不是当前开发顺序。

## 设计时点功能清单（历史差距）

| 新ID | 旧ID | 功能/原实现差距 | 优先级 | 处置/验证状态 |
| --- | --- | --- | --- | --- |
| F001 | F02 | 工具有文本结果/签名绑定；补结构化结果和完整参数校验 | P0 | 确定开发，未实现 |
| F002 | F01 | cwd/局部diff已有；补任务契约、固定Git基线和Worktree | P0 | 确定开发，未实现 |
| F003 | F05 | Session/Undo已有；补SQLite任务/动作、取消及有限恢复 | P0 | 确定开发，未实现 |
| F004 | F03 | 工具名审批/Plan已有；补统一分发、路径和任务作用域 | P0 | 确定开发，未实现 |
| F005 | F06 | 回调/展示已有；补持久事件、审计、有界工件和报告 | P0 | 确定开发，未实现 |
| F006 | F07 | 压缩/usage/重试已有；补完整预算、事实和统一尝试 | P0 | 确定开发，未实现 |
| F007 | F04 | 子进程/timeout已有；补Docker统一执行和资源生命周期 | P0 | 确定开发，真实Docker待验 |
| F008 | F08 | 读改测原语已有；补业务编排和独立可信验证 | P0 | 确定开发，未实现 |
| F009 | F09 | 软件测试已有；补冻结任务、效果与故障评测 | P0 | 确定开发，无修复率数据 |
| F010 | F10 | 无完整原生SKILL.md链路；补精简显式Skills | P1 | 确定开发，收益未测 |
| F011 | F11 | grep/glob已有；补Python AST/符号/预算RepoMap | P1 | 确定开发，收益未测 |
| F012 | F12 | 历史/摘要已有；补人工确认的独立Memory | P1 | 确定开发，收益未测 |

规格及全部路径见 [总方案](../../PLANS.md)；依赖见 [开发顺序](feature_dependencies.md)；原能力具体源码和历史验证见本文保留表与 复现报告（历史本地证据未公开）。

## 保留与优化

保留下方B01—B16上游能力。Loop/Function Calling/工具注册/Plan/Todo/MCP/Session/压缩/Hooks/文件Undo/审批/Subagent/线程池/流式/usage/重试/文件搜索Shell均非首次新增。优化归属：Tools→F001/F004/F007，Session/Checkpoint任务关联→F003，流式与证据→F005，LLM/Context→F006，业务读改测闭环→F008。通用chat保留；受控task第一版顺序动作、不默认AgentTool、不装配未知Hook/MCP。

## 条件扩展与不建议项

X001（旧F13）协作治理/单多对照、X002（旧F14）远端只读Issue、X003（旧F15）候选测试、X004（旧F16）薄FastAPI/SSE、X005（旧F17）向量/混合检索均非默认验收；启动条件见总方案。排除默认完整WebSocket/工作台、Redis/PG、常驻Swarm/邮箱/多终端、产品自动commit/push/merge/deploy、不透明自动Skills和自动永久Memory，原因是没有相应业务必要性、会扩大可信边界并削弱主线。

## 最终场景、架构与项目互补

MendTrace是固定版本Python仓库的受控诊断/补丁/独立验证CLI；Issue/失败测试/日志是输入渠道，只读归因是条件不足备选。Windows控制面+本地Docker Linux执行面，SQLite单数据库+文件工件；保留原同步Loop。Adaptive-rag负责版本知识、数据权限、索引/发布与引用质量，两者独立运行/数据库/评测，无统一Runtime。

## 附录：阶段六原文（历史证据，范围/编号以以上阶段七为准）

# CoreCoder 第六阶段功能差距与定选矩阵

日期：2026-11-29。主线已获用户确认：保留通用Coding Agent内核，面向固定版本Python仓库做受控诊断、修复与独立验证。**本文件是阶段六最终范围建议稿，功能方案待用户审阅，不是代码实现或开发授权。**

74条原始候选逐项覆盖，另列16项基线保留能力；合并成17个评估组合，避免把元数据/发现/注册算作多个独立产品。P0共9组合、P1共3组合纳入建议范围；P2共5组合仅作条件候选，不纳入默认验收。条目数不是需新增的模块数。

## 口径与证据

- C：原项目已完整实现（限定原声明范围，不代表生产成熟或所有模型实测）。P：已有部分实现。G：已有实现但存在目标场景明显不足。M：未见完整原生实现。U：行为/效果尚未核验。X：不适合当前范围；该类另记实际源码状态，不能用“不推荐”冒充实现事实。
- 源码实现状态、运行验证程度和本轮采用决策分列；具体优先级按业务必要性/依赖，不按工期或名词热度。P0不是必须按表序开发，P1不是无关紧要，P2也不是已经批准实施。
- 固定基线v0.23.0 / 8844c683af626ceef03ad31e6d34a9c234fc540b。本轮本地关键入口重读，既有37文件参考复核、软件测试及真实只读证据沿用；不重复招聘/项目筛选或把旧测试当本轮新验证。
- 输入原文候选保存在清单（历史原件仅本地归档）；完整机器矩阵、20项评估、资源门槛见selection.json（历史原件仅本地归档），技术评估正文见technical_assessment.md（历史原件仅本地归档）。F编号为本轮功能组合；第四阶段机制编号一律写R4-F，避免混淆。

## 一、保留的16项上游能力

| ID | 原能力 | 状态 | 处置与边界 | 证据 |
| --- | --- | --- | --- | --- |
| B01 | Agent Loop | C | 循环、轮数上限、模型工具反馈；保留，不重写内核。 | AG |
| B02 | Function Calling | C | Schema和流式tool_calls解析已有；完整业务校验由F02增强。 | LLM |
| B03 | 工具注册与Schema | C | 内置8工具与名称分发已有；基础Registry保留。 | TOOLS |
| B04 | Plan Mode与Todo | C | 只读开关/清单已有；任务状态不可重复用Todo代替。 | PERM |
| B05 | MCP | C | 协议工具/资源/提示已有，外部业务服务与OAuth未验。 | MCP |
| B06 | Session保存/恢复/目录操作 | C | messages归档/分叉/比较/导出已有，非副作用恢复。 | SESSION |
| B07 | 上下文压缩 | C | 原有三层压缩/配对保留，F07优化输入预算与保真。 | CTX |
| B08 | Pre/Post Hooks | C | 原Hook机制保留，受控模式策略由F03增强。 | HOOK |
| B09 | 文件Checkpoint与Undo | C | 字节撤销已有，不称新增完整回滚。 | CP |
| B10 | 工具级权限审批 | C | y/a/n和持久授权已有，任务边界另扩展。 | PERM |
| B11 | Subagent与依赖分工 | C | 独立历史/任务波次已有，不把多角色作为个人首次新增。 | SUB |
| B12 | 工具线程池并行 | C | 并发与写锁已有，不新增同名线程池。 | AG |
| B13 | 文本/reasoning协议流式 | C | 流式回调和协议处理已有，真实thinking边界仍待验。 | LLM |
| B14 | usage与费用估算 | C | 已有计数/价格未知返回None，任务预算是新增。 | LLM |
| B15 | 模型重试与fallback | C | 已有瞬时故障与备选策略，不写为首次自动恢复。 | LLM |
| B16 | 文件/搜索/Shell原语 | C | 读写编辑/glob/grep/bash已有，业务控制与后端为增量。 | FILES |

## 二、74项候选逐项矩阵

| ID | 候选 | 状态 | 优先级 | 组合 | 采用范围/实际不足 | 证据 |
| --- | --- | --- | --- | --- | --- | --- |
| G1-01 | 原生 Agent Skills | M | P1 | F10 | 无原生SKILL.md执行链；只新增规程发现与加载，不替代MCP | SCAN |
| G1-02 | SKILL.md 元数据解析 | M | P1 | F10 | 解析name/description/可调用性等少字段，坏元数据拒绝 | SCAN |
| G1-03 | Skills 自动发现与注册 | M | P1 | F10 | 用户/项目两级发现与冲突提示；不建插件市场 | SCAN |
| G1-04 | 显式调用与自动匹配 | M | P1 | F10 | 纳入显式加载；只做透明关键词候选提示，不做不受控自动执行 | SCAN |
| G1-05 | Skills 渐进式披露 | M | P1 | F10 | 目录元信息与正文按需注入，共享上下文预算 | SCAN |
| G1-06 | 独立长期 Memory | M | P1 | F12 | 独立长期记忆纳入受控范围，不能用Session冒充 | SESSION |
| G1-07 | 跨会话记忆 | P | P1 | F12 | 已有跨进程消息恢复，无独立跨任务知识治理 | SESSION |
| G1-08 | 记忆持久化 | P | P1 | F12 | 已有消息/Checkpoint落盘，无长期知识存储；新增SQLite表 | SESSION |
| G1-09 | 记忆检索 | M | P1 | F12 | 先来源/版本过滤＋关键词检索，不默认向量库 | SCAN |
| G1-10 | 记忆更新及删除 | M | P1 | F12 | 人工确认、更新/删除/过期/禁用，保留来源 | SCAN |
| G1-11 | 上下文管理增强 | G | P0 | F07 | 已有三层压缩；补全请求预算与权威任务事实，不重复压缩器 | CTX |
| G1-12 | Token Budget | P | P0 | F07 | 有usage/成本/轮数，没有统一共享预算与未知价格策略 | LLM |
| G1-13 | 模型 Provider 抽象 | P | P0 | F07 | 已有LLM/LiteLLM适配；统一最小协议和能力声明，不建全供应商路由 | LLM |
| G1-14 | 模型调用错误恢复 | G | P0 | F07 | 已有瞬时故障重试/fallback；补停止原因、预算与未知费用 | LLM |
| G2-01 | 工作区文件访问限制 | M | P0 | F03 | 读写搜文件尚无强制工作区根边界 | FILES |
| G2-02 | 路径安全校验 | P | P0 | F03 | Path.resolve/Session ID校验已有；不等于统一路径授权 | FILES |
| G2-03 | 细粒度工具权限 | P | P0 | F03 | 现有工具名授权；补参数/路径/操作与资源范围 | PERM |
| G2-04 | 工具审批机制增强 | G | P0 | F03 | 审批持久化和Plan已有；补任务作用域及不可绕过约束 | PERM |
| G2-05 | Docker 沙箱执行 | M | P0 | F04 | 纳入Docker执行后端目标，先核验引擎/镜像/挂载；不可用时禁止静默退回宿主执行不可信任务 | SCAN |
| G2-06 | 独立执行环境 | P | P0 | F04 | 已有子进程/cwd，不是受限执行环境；文件与Shell统一后端 | BASH |
| G2-07 | 工具执行超时 | G | P0 | F04 | Bash/Hook/MCP有超时；补总体期限、取消与子进程回收 | BASH |
| G2-08 | 工具执行结果截断 | G | P0 | F06 | 已有展示截断；补捕获上限/完整工件引用，避免无界内存与丢证据 | BASH |
| G2-09 | Hooks 扩展 | G | P0 | F03 | 已有Pre/Post Hook；补信任与失败策略，受控模式无授权Hook不运行 | HOOK |
| G2-10 | 工具调用审计 | P | P0 | F06 | CLI回调/Hook日志能力已有；补任务动作关联和持久审计 | CLI |
| G2-11 | Checkpoint 增强 | P | P0 | F05 | 文件字节Undo已有；新增任务/动作归属与受限恢复，不做全副作用事务 | CP |
| G2-12 | 失败恢复及回滚 | P | P0 | F05 | Session和文件撤销不等于任务恢复；只恢复明确状态，未知动作先核实 | CP |
| G3-01 | Git 集成 | M | P0 | F01 | 记录base/dirty/允许范围，保护用户改动；不自动commit/push | SCAN |
| G3-02 | Git Worktree | M | P0 | F01 | 选任务级Worktree作推荐工作副本；不是沙箱，不强制重置分支/清理 | SCAN |
| G3-03 | GitHub Issue 获取与分析 | M | P0 | F01/F14 | P0接收本地Issue文本快照；远端只读拉取为P2，不做写回机器人 | SCAN |
| G3-04 | 代码仓库索引 | M | P1 | F11 | Python定义/import索引及增量失效，不做全语言平台 | SCAN |
| G3-05 | AST 分析 | M | P1 | F11 | 先标准库ast，动态调用不声称可精确解析 | SCAN |
| G3-06 | Repo Map | M | P1 | F11 | 按预算输出路径/符号/行号地图，与grep基线比较 | SCAN |
| G3-07 | 符号级代码检索 | M | P1 | F11 | 符号名/定义定位保留读文件证据 | SCAN |
| G3-08 | 代码语义检索 | M | P2 | F17 | 条件候选，本轮不纳入默认范围；需先证明优于grep/AST | SCAN |
| G3-09 | 混合检索 | M | P2 | F17 | 稀疏/结构检索保留，向量混合需实验再开启 | SCAN |
| G3-10 | Bug 定位 | P | P0 | F08 | 已有搜索/模型诊断原语，补可复现输入和位置证据，不承诺万能定位 | AG |
| G3-11 | 自动代码修复 | P | P0 | F08 | 已有模型读改工具链；新增受控修复任务闭环，不重复基础edit | AG |
| G3-12 | 自动测试生成 | P | P2 | F15 | 已有模型写测试原语/演示；候选生成可选，不作最终可信裁判 | AG |
| G3-13 | 测试反馈驱动的二次修复 | P | P0 | F08 | 模型能根据bash结果继续，但无强制有界验证状态；补可信反馈闭环 | AG |
| G3-14 | Git Diff 分析 | M | P0 | F01 | 现有/diff仅路径列表，新增真实Git补丁/初始dirty归属 | CLI |
| G3-15 | 修复结果验证 | P | P0 | F08 | 已有pytest反馈，无独立固定验证器/受保护验收规则 | BASH |
| G3-16 | Patch 和诊断报告生成 | P | P0 | F06/F08 | edit返回局部diff；新增完整patch、诊断和测试证据包 | FILES |
| G4-01 | Subagent 管理增强 | P | P2 | F13 | 保留原AgentTool；增强角色范围/独立资源/共享预算需条件启用 | SUB |
| G4-02 | Agent 间通信 | M | P2 | F13 | 只评估结构化父子结果/进程内消息，常驻邮箱Swarm不默认纳入 | SUB |
| G4-03 | Agent 任务分配 | C | 保留 | F13 | 已有task/tasks/name/depends_on分配，不重新实现 | SUB |
| G4-04 | 多 Agent 协作 | C | 保留 | F13 | 已有团队报告/依赖波次；真实质量仍未评测 | SUB |
| G4-05 | 任务状态机 | M | P0 | F05 | 新增任务/动作状态与unknown结果，不用Todo代替 | SCAN |
| G4-06 | 任务持久化 | M | P0 | F05 | 任务事实采用SQLite；Session另保存对话 | SESSION |
| G4-07 | 任务重试 | P | P0 | F05 | 已有模型重试；任务层仅对可证明安全的操作有界重试 | LLM |
| G4-08 | 任务取消 | P | P0 | F05 | 已有Ctrl+C消息修复；补任务级取消与资源关闭 | AG |
| G4-09 | 并发任务调度 | P | P2 | F13 | 已有线程池和依赖波次；持久并发调度不默认新增 | SUB |
| G4-10 | 独立工作目录 | P | P0 | F01 | 已有CLI cwd和教学目录；新增带基线/归属的任务工作副本 | BASH |
| G5-01 | FastAPI 服务接口 | M | P2 | F16 | 条件候选薄API；CLI闭环完成前不新增业务后端平台 | SCAN |
| G5-02 | SSE 实时事件流 | M | P2 | F16 | CLI流式不是Web SSE；只有服务化需求才做事件订阅 | CLI |
| G5-03 | WebSocket | X | 不推荐 | F16 | 无双向实时控制必要证据；现有未实现，默认排除 | SCAN |
| G5-04 | Web 可视化工作台 | X | 不推荐 | F16 | 完整工作台扩大范围；本轮只纳入CLI/文件证据，薄轨迹查看可后评 | SCAN |
| G5-05 | Agent 执行轨迹展示 | P | P0 | F06 | 已有终端回调；默认CLI摘要＋可读报告，Web轨迹展示为P2 | CLI |
| G5-06 | SQLite 或 PostgreSQL | M | P0 | F05 | 选标准库SQLite作为任务/记忆元数据存储；本项目不默认引入PostgreSQL | SCAN |
| G5-07 | Redis | X | 不推荐 | F05 | 没有跨节点缓存/队列需求证据，不为技术名词加入Redis；现有未实现 | SCAN |
| G5-08 | 异步任务 | P | P2 | F13 | 已有线程并行；持久后台异步任务不等于现有能力，暂不默认建设 | SUB |
| G5-09 | 日志及监控 | P | P0 | F06 | 已有logging和CLI输出；补关联ID/错误分类/持久记录 | CLI |
| G5-10 | 可观测性 | P | P0 | F06 | 有回调无完整任务观测；先事件＋工件，不默认监控平台 | CLI |
| G5-11 | Docker 部署 | M | P2 | F04/F16 | 区分P0受限执行镜像与P2应用/Compose分发部署，不声称已有Docker部署 | SCAN |
| G6-01 | Agent Evaluation | P | P0 | F09 | 已有软件测试，不是领域任务评测；新增冻结任务与独立结果 | TESTS |
| G6-02 | 工具调用正确性评测 | P | P0 | F09 | 有工具单测和真实read_file；补任务级参数/授权/结果关联评测 | TESTS |
| G6-03 | Bug 修复成功率 | M | P0 | F09 | 没有修复率数据；先定义分母、通过规则与不可复现分类 | TESTS |
| G6-04 | 测试通过率 | P | P0 | F09 | 有pytest结果；补基线/修复后/回归的任务级指标 | TESTS |
| G6-05 | 任务完成率 | M | P0 | F09 | 区分verified/failed/blocked/stopped/unknown，不能凭模型完成话术计数 | AG |
| G6-06 | Token 消耗 | C | P0 | F07/F09 | 原生usage累计已有；新增任务/动作/重试聚合与估算边界 | LLM |
| G6-07 | 执行耗时 | P | P0 | F06/F09 | 有演示/命令耗时记录；补任务动作计时与环境说明 | BASH |
| G6-08 | 权限拦截测试 | G | P0 | F03/F09 | 现有权限单测有基础，补跨路径/Hook/MCP/Plan绕行负向案例 | TESTS |
| G6-09 | 上下文压缩有效性 | U | P0 | F07/F09 | 软件压缩已测；真实任务事实保持/效果尚未核验，新增固定事实检查与消融 | CTX |
| G6-10 | 单 Agent 与多 Agent 对照评测 | U | P2 | F13/F09 | 脚本多角色演示不是质量对照；单Agent基线完成后再做 | SUB |
| G6-11 | 失败案例分析 | P | P0 | F09 | 已有失败日志和排错；新增统一错误分类、逐任务失败工件和复盘 | TESTS |

## 三、建议交付范围

| 组合 | 优先级 | 内容 | 当前状态 |
| --- | --- | --- | --- |
| F01 | P0 | 仓库任务契约、Git基线与独立Worktree | 建议纳入，未实施 |
| F02 | P0 | 结构化工具结果、参数验证与兼容渲染 | 建议纳入，未实施 |
| F03 | P0 | 统一路径、工具、审批与Hooks/MCP策略 | 建议纳入，未实施 |
| F04 | P0 | 受限执行后端、Docker与超时取消边界 | 建议纳入，未实施 |
| F05 | P0 | SQLite任务事实、状态机、取消与有限恢复 | 建议纳入，未实施 |
| F06 | P0 | 持久事件、审计、完整工件与诊断报告 | 建议纳入，未实施 |
| F07 | P0 | 统一上下文/Token预算、事实保留与模型恢复 | 建议纳入，未实施 |
| F08 | P0 | 受控修复流程与独立可信验证器 | 建议纳入，未实施 |
| F09 | P0 | 冻结任务集、故障评测与逐任务指标 | 建议纳入，未实施 |
| F10 | P1 | 精简原生Skills与渐进披露 | 建议纳入，未实施 |
| F11 | P1 | Python AST索引、符号检索与预算内Repo Map | 建议纳入，未实施 |
| F12 | P1 | 人工确认的长期Memory与轻量召回 | 建议纳入，未实施 |
| F13 | P2 | 子任务资源、角色约束与协作对照 | 条件候选，非默认范围 |
| F14 | P2 | 远端只读GitHub Issue适配 | 条件候选，非默认范围 |
| F15 | P2 | 候选测试生成 | 条件候选，非默认范围 |
| F16 | P2 | 薄FastAPI/SSE与轨迹查看/分发 | 条件候选，非默认范围 |
| F17 | P2 | 向量语义与混合代码检索 | 条件候选，非默认范围 |

## 四、证据索引

- SCAN：reports/CoreCoder/source_orientation_2026-11-29_g1m366em/source_inventory.json（历史原件仅本地归档）；固定包26个Python文件及第四阶段静态审查；缺失仅限定本基线，非断言所有未来版本。
- AG：[references/CoreCoder/corecoder/agent.py](../../mendtrace/agent.py)；Agent.chat/_exec_tool/_answer_pending_tool_calls；既有Loop、签名绑定、中断。
- FILES：[references/CoreCoder/corecoder/tools/read.py](../../mendtrace/tools/read.py)、[references/CoreCoder/corecoder/tools/write.py](../../mendtrace/tools/write.py)、[references/CoreCoder/corecoder/tools/edit.py](../../mendtrace/tools/edit.py)、[references/CoreCoder/corecoder/tools/glob_tool.py](../../mendtrace/tools/glob_tool.py)、[references/CoreCoder/corecoder/tools/grep.py](../../mendtrace/tools/grep.py)；文件/搜索直接访问路径，edit有唯一替换与局部diff。
- PERM：[references/CoreCoder/corecoder/permissions.py](../../mendtrace/permissions.py)、[references/CoreCoder/corecoder/agent.py](../../mendtrace/agent.py)；Permission.check和Agent._permit；工具名授权与Plan优先。
- BASH：[references/CoreCoder/corecoder/tools/bash.py](../../mendtrace/tools/bash.py)、[references/CoreCoder/corecoder/shell.py](../../mendtrace/shell.py)；超时/非零码/输出截断/cwd与Shell路由已存在。
- HOOK：[references/CoreCoder/corecoder/hooks.py](../../mendtrace/hooks.py)；Pre/Post、exit2、超时/错误跳过行为。
- CP：[references/CoreCoder/corecoder/checkpoints.py](../../mendtrace/checkpoints.py)；record/wrote/undo；持久文件字节快照，不是任务事务。
- SESSION：[references/CoreCoder/corecoder/session.py](../../mendtrace/session.py)；保存messages/model/id/time；不包含完整任务事实。
- CTX：[references/CoreCoder/corecoder/context.py](../../mendtrace/context.py)、[references/CoreCoder/corecoder/agent.py](../../mendtrace/agent.py)；三层压缩、tool配对、每轮system/Todo拼接，质量与预算另评。
- LLM：[references/CoreCoder/corecoder/llm.py](../../mendtrace/llm.py)、[references/CoreCoder/corecoder/config.py](../../mendtrace/config.py)；OpenAI兼容/LiteLLM、usage/cost、重试/fallback已有；可选真实provider未验。
- SUB：[references/CoreCoder/corecoder/tools/agent.py](../../mendtrace/tools/agent.py)、[references/CoreCoder/corecoder/agent.py](../../mendtrace/agent.py)；task/tasks/depends_on、独立消息、线程池与共享资源。
- CLI：[references/CoreCoder/corecoder/cli.py](../../mendtrace/cli.py)；交互/回调/斜杠命令；/diff只列路径，非Web。
- MCP：[references/CoreCoder/corecoder/mcp.py](../../mendtrace/mcp.py)、[references/CoreCoder/corecoder/mcp_http.py](../../mendtrace/mcp_http.py)；stdio/HTTP及tools/resources/prompts，本地fixture已验。
- TOOLS：[references/CoreCoder/corecoder/tools/base.py](../../mendtrace/tools/base.py)、[references/CoreCoder/corecoder/tools/__init__.py](../../mendtrace/tools/__init__.py)；8个内置实例、schema和文本结果。
- TESTS：[references/CoreCoder/tests](../../tests)、reports/CoreCoder/reproduction_report.md（历史原件仅本地归档）、reports/CoreCoder/feature_extensions_check_2026-11-29_7dwz5d2o/commands.json（历史原件仅本地归档）；软件/Mock/本地fixture与历史最小真实读取；不等同新业务效果。

## 五、关键设计取舍

1. **P0闭环**：任务/基线→结果与策略→受限执行→持久事实/证据→预算→独立验证→领域评测。缺任一关键边界都不能仅凭模型完成话术宣称受控修复。
2. **P1上下文配套**：精简显式Skills、Python AST/Repo Map、人工确认Memory。保留grep、原压缩与Session；给出无增强基线，不把未来收益当事实。记忆默认人工确认、显式召回，自动提取/永久写入不纳入。
3. **P2有条件才做**：子任务增强/单多对照、远端Issue读取、候选测试生成、薄API/SSE/轨迹视图、向量/混合检索。当前不把这些写进默认验收；完整WebSocket/工作台/Swarm/Redis/默认PG排除。
4. **存储选择**：任务和Memory采用一个SQLite数据库内分离的事实表/知识表；文件保存大输出和patch，Markdown为导出/报告。避免双向真源与多中间件。SQLite写并发和事务窗口必须测，不宣称天然无限扩展。
5. **执行选择**：Worktree是任务副本首选；Docker是目标受限执行后端，二者不是同一能力。Docker条件待核验，不能以普通目录代替强隔离验收。模型控制面不把凭据传入任务执行面。
6. **策略选择**：受控任务中所有文件/搜索/Shell必须经过统一策略/后端；不透明MCP和未审查Hook默认禁用，不能借原有通用扩展逃逸边界。原能力保留不等于受控任务默认全部放行。
7. **验证选择**：冻结验收测试/配置/runner与基线，从允许patch重建验证环境；生成测试仅作候选。防改测试仍需负向验证，逻辑上的“独立”不是已证明的物理安全。
8. **依赖选择**：默认新增Python依赖仅拟议jsonschema和PyYAML，sqlite3/ast等用标准库；Git/Docker属于外部工具。可选FastAPI/向量模型/框架未选择、未安装。

## 六、完成标准、资源门槛与未验项

- P0：固定任务可复现失败；只修改允许实现；生成patch与完整证据；独立验证判定；失败/阻塞/拒绝/停止/未知可区分；敏感信息不入日志；取消/恢复不盲目重放副作用。
- P1：各提供器有来源、失效/预算和拒绝路径；相对无增强基线有逐任务对照。无收益或有害时不默认注入，不能为展示技术强开。
- P2：先满足所列前置与明确需求/对照收益，再单独纳入范围；不阻塞P0/P1验收。
- 尚未核验：Docker资源与平台适配、具体配额/预算、真实业务任务/gold与许可、真实压缩/多Agent质量；不得用本轮文档检查填成通过。
- 第三阶段知识缺口需在模块实施前补读。本轮只定范围和依赖，不创建开发目录、不编写核心代码、不安装依赖、不运行模型/效果测试。

功能依赖见[feature_dependencies.md](feature_dependencies.md)。下一阶段才拆开发阶段、接口与任务书；先获用户对范围的反馈，不按本表优先级盲目线性开发。
