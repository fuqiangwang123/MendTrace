# F004学习：统一工具分发、路径授权和审批

## 背景、输入输出与实际范围

旧工具名级别的yes不代表任意文件访问许可。F004复用同步Agent Loop和F001结果、F002冻结工作区、F003 SQLite，
增加显式受控分发器；原chat保留既有权限、Hook和并行行为。上游MIT声明及来源不变。
输入为ToolCall、冻结工作区、TaskStore及有效Lease；输出为带任务/动作/调用身份的ToolResult和持久审批/动作事实。
默认不装配外部服务器，不自动读取目标Hooks/MCP配置，不启动真实模型API。

纯路径与策略测试不是OS安全沙箱证明。F007的真实只读挂载/进程隔离及F008独立验证仍需后续验收；本功能不提供宿主Shell回退。

## 实施设计与调用链

```mermaid
flowchart LR
    A[Agent单个或批量调用] --> B[ToolDispatcher顺序边界]
    B --> C[Schema及任务/路径/Plan检查]
    C --> D[精确作用域审批]
    D --> E[SQLite动作意图提交]
    E --> F[执行前复核及共享文件操作]
    F --> G[结构化结果提交]
    G --> H[声明式Hook提案重新分发]
```

- policy/paths.py：PathMapper把相对虚拟路径映射到指定checkout，拒绝穿越、UNC/盘符、大小写别名、链接/junction及hardlink。
  Git/env禁止访问；写入额外保护tests、runner、配置等资产，并检查TaskSpec允许范围。glob/include模式不允许越界。
- policy/operations.py：已验收F004.1的唯一规范化算法，冻结JSON字符串和SHA256；参数只保存hash，不把content写入审批scope。
- policy/engine.py：状态/取消→Plan及保护规则→精确操作快照→allow/ask。强制拒绝不进入批准流程。
- policy/approvals.py：SQLite请求/决定，绑定任务、输入版本/hash、工具、参数hash、路径、写前hash/权限和策略版本，带有限有效期。
  没有终端时形成pending请求和blocked任务，不隐式yes；旧批准不能跨任务/策略/参数/文件状态复用。
- runtime/dispatcher.py：唯一受控入口，拒绝未知能力和原始bash/agent；所有受控批量顺序执行，校验结果身份。
  先落意图再执行，失去可信结果记unknown；内部异常不回显敏感参数。执行前再次核验路径、操作hash、审批和租约。
- policy/files.py：受控write/edit共用F002 apply_changes及预期hash，保留EOL、权限与撤销journal，拒绝冲突；旧chat文件工具不改语义。
- policy/hooks.py：仅显式登记的有界声明式提案，冻结参数并重新经过完整分发；最多一层触发，不运行目标脚本或任意Python回调。
- policy/extensions.py：显式TrustedServer目录，仅允许已安装绝对可执行文件和获准工具名，检查重复名/Schema/超时，失败关闭进程。
  stdio客户端使用最小环境，父进程凭据不默认转发；不信任readOnlyHint，外部调用始终需要精确批准，Plan下拒绝。
- agent.py：可选dispatcher模式，使用其工具清单；不重复运行旧Hook/Permission。阻塞后停止追加模型请求，等待显式处理。

控制流由可信控制面选择；模型、Issue、Skill、Memory和目标配置都不能登记能力或批准自己。
物理路径仅在真正执行前注入工具；审批和身份使用稳定虚拟路径及hash。TaskStore保存事实，模型文本不能将unknown改成成功。

## Python知识、设计取舍和真实问题

frozen dataclass承载绑定/上下文，JSON快照隔离可变参数；Protocol式组件边界保留原同步内核。
RLock允许同一受控文件调用在共享锁内重入F002操作，避免普通Lock嵌套死锁；不承诺阻止任意外部进程写文件的OS级TOCTOU。
审批不持事务等待用户；新输入状态使operation_hash变化，只有显式可信决定可写批准记录。

真实发现：旧Windows write_text会把LF转换为CRLF；受控写改用已有F002原始字节/EOL保护，不降低断言。
MCP关闭增强遇到现有GatedStdout测试包装器没有close方法，改为仅对支持close的流关闭；保留旧进程重连/迟到回复断言。
MCP旧chat仍默认继承环境，新受控装配明确inherit_env=False；父进程退出/关闭测试不等于任意宿主进程树的安全隔离证明。
当前受控MCP只显式装配stdio，原chat HTTP协议继续保留；没有增加默认外部连接或付费API。

## 验证、体验与边界

```text
python -m pytest tests/unit/test_policy_paths.py tests/unit/test_policy_operations.py tests/unit/test_policy_engine.py tests/unit/test_policy_approvals.py -q
python -m pytest tests/integration/test_dispatch_policy.py -q
python scripts/verify.py --demo
```

以真实临时Worktree和SQLite检查非法路径零执行、Plan优先、批准失效、单/多调用、取消、EOL和Hook提案。
stdio FakeServer检查最小环境、未知服务不启动、Schema/重名失败关闭、调用超时和父进程回收；不冒充真实外部服务效果。
断点：normalize_operation、PolicyEngine.evaluate、ApprovalService.approved、ToolDispatcher._dispatch和GuardedFileTool.execute_result。
实际测试/审查/CI结果在后续验收记录和PROGRESS追加，不预填完整功能通过。

## 面试问答与练习

1. 为什么工具名allow不够？同一write_file可以修改允许源码或受保护测试，必须绑定路径和具体操作。
2. 为什么审批hash含文件前置状态？用户在审批期间改了文件，旧批准不能授权覆盖新内容。
3. 为什么Plan检查在审批前？授权不能覆盖强制只读限制，历史yes不能扩权。
4. 为什么受控批量顺序执行？便于审批、动作记账和文件冲突控制；旧chat仍保留线程池。
5. Hook如何不绕过策略？仅生成新提案，每个新操作重新分发和审批，不能原地修改已批准参数。
6. MCP readOnlyHint能否成为权限证明？不能，它是远端声明；显式信任、最小环境、精确批准和后端隔离分别承担不同职责。

练习：在临时任务请求写入src/app.py，取得pending请求后更改文件或策略版本，观察旧批准失效；开启Plan再次调用，确认零写入。

## 子任务审查记录

F004.2策略独立测试31 passed；审批/策略组合34 passed；扩展与旧MCP兼容回归45 passed；随后权限/Hook/Plan/安全矩阵组合53 passed。
扩展审查修复关闭流时对GatedStdout包装器的兼容问题，保留全部重连与迟到响应断言。补上审批过期/跨任务失效、Hook冻结提案、CRLF保持、意图提交后用户改文件不覆盖、旧yes不能覆盖Plan等负向测试。
新增task approvals --task-id <ID> --database <控制面SQLite>查看精确请求，task approve --request-id <ID> --decision approved或denied --database <同一SQLite>只记录决定；不会自动将blocked改为running或重放动作。
Agent在blocked/终态下不再发起模型请求；资源恢复与F007/F008真实验证仍按原依赖执行。

## 集中验收（2026-12-02）

scripts/verify.py --demo：952 passed、2 skipped（Windows平台）、1 deselected（付费live），265.53秒。
Ruff/compileall/pip check/工程门禁及离线demo通过；sdist/wheel、Twine、分发隐私和独立安装wheel检查通过，54源码一致，资源测试43 passed/1 skipped。
专门自审/测试质量检查覆盖能力、权限优先级、输入快照、执行前变化、事务/资源释放、旧接口及敏感输出。
本次不运行付费模型或真实外部MCP；Fake stdio为真实本地子进程协议夹具。旧HTTP测试服务stderr和anyio测试重写警告保留。
Docker引擎已连接，F007系统挂载/资源隔离与F008验证按其原任务另验，不把本功能策略测试当OS沙箱证明。
远端CI尚待核验，功能状态不提前COMPLETED。

F004正式远端验收：源码b5351715dc749f03f19c257db5de07fa62a87320，[CI 46797168022](https://github.com/fuqiangwang123/MendTrace/actions/runs/46797168022)全部15项成功（3 OS×4 Python、lint、package、scope）；develop SHA已真实核对。子任务及功能门禁COMPLETED，继续F005。main不自动合并。
