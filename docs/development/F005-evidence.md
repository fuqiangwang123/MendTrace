# F005 事件、工件与报告

## 实施设计与边界

SQLite 为任务事实唯一真源。追加 v2 迁移，不修改已发布 v1 SQL；events 按 task_id 单调排序，动作意图/结果与事件共用短事务。JSONL 仅为导出，不参与恢复。事件只保存版本化结构化字段，不记录私密推理、完整配置或环境。

工件分块脱敏后落盘，使用原子改名、SHA256、SQLite 登记；登记前验证实际文件。默认每动作 10 MiB、预览 16 KiB、每任务 100 MiB，超限仍排空管道，分别报告预览截断与捕获不完整。磁盘和数据库失败不得转换为成功。任务额度通过 SQLite 预留，双管道共享动作额度。

报告读取 SQLite 和校验后的工件，不调用模型，不将模型成功文本视为独立验证。显式新输出目录，拒绝覆盖；原始输入/补丁 hash 与脱敏导出内容的 hash 分开记录。F008 未产生可信验证时 verdict 保持 unknown。

实施顺序按唯一队列 F005.1 事件与迁移 → .2 工件 → .3 有界捕获 → .4 事务集成 → .5 报告 → .6 故障验收。各单元局部测试、自审、安全检查、独立本地提交；完整功能回归和 CI 后才标记 COMPLETED。

## 当前实际实现

F005.1：Event/EventSink、事件类型白名单、每任务有序游标、动作归属检查、64 KiB payload 上限和显式脱敏；v1→v2 原地迁移保留历史事实及原 checksum。后续集成与完整验收尚未完成。

F005.2：ArtifactStore/CaptureLimits 使用真实文件与 SQLite 预留；超额继续读取但只保留前缀，complete=false。verify 对比登记元数据、大小及实际 SHA256，缺失/损坏/别名拒绝。原子改名失败保留 .part，不登记不存在的文件。8 项真实文件单测覆盖重开、修改、跨任务、硬链接、预览、限额和读/改名故障；与事件单测合计 18 passed。自审补充动作累计额度检查、close 故障保护和脱敏占位符本身与已知值重叠的处理。

F005.3：capture_streams 同时排空资源所有者提供的 stdout/stderr，共享动作额度；不创建执行命令或宿主回退。所有者负责 wait(timeout)/stop()，超时保留已捕获证据并单独标记 timed_out。真实合成子进程双管道各 8 MiB、总捕获限制 100000 字节可退出，超时输出经脱敏且仍可校验；24 项局部/集成测试通过。完整管道证据与成功执行是不同字段，不将前者作为后者。

F005.4：TaskStore 在创建/状态/取消/租约/动作的同一事务追加事件；审批服务也使用同库事务。Dispatcher 的拒绝与 Hook 提议持久化，审计失败不被转换为执行许可。finish_action 返回与数据库一致的脱敏有界预览，重复结算不重复事件。156 项原状态/审批/分发及事件回归通过；4 项额外事务故障集成测试验证开始失败零执行、结束失败保留 running 未决意图、取消回滚、动作身份及秘密不入结果。没有把 SQLite 原子事务描述为外部操作 exactly-once。

F005.5：ReportBuilder 从同一 SQLite 快照生成 result.json/report.md/events.jsonl 和带 hash 的 manifest.json。报告新目录独占创建，失败保留 .incomplete；工件缺失/损坏/不完整列入问题，独立验证未知不会因模型文本转成功。已有 F002 patch 只读校验后复制，包含已知秘密则保留原 hash 并拒绝导出原文；不伪造脱敏补丁原 hash。CLI 的 --output 配合显式 --database/--artifact-root，旧 patch 导出保持兼容。8 项报告集成验证通过，含重复导出一致、缺工件、限额、秘密补丁及损坏 JSONL 尾行。

F005.6：故障集增加并发事件顺序、磁盘打开失败仍排空、审计落库失败遗留只读可查孤儿、清理失败保持主错误、32 MiB 生成流捕获峰值内存小于 4 MiB、重叠凭据和占位符脱敏。原文件不删除、不将孤儿自动补登记为有效证据。完整功能验收另记录真实全量结果及远端 CI，局部通过不代表整体完成。

## 学习：背景、职责与调用链

日志描述观察，任务事实决定下一步许可；二者不能只靠打印先后顺序关联。外部执行不能与 SQLite 原子提交，所以采用“已提交意图 → 外部执行 → 已提交结果”。断电处于中间窗口时保持未决，不盲目重放。

`TaskStore.begin_action` 的输入是已校验租约、call ID、参数 hash，输出 action ID。它把 actions 插入与 action.started 事件放在同一 connection；EventSink 不自行开启嵌套事务。`finish_action` 接收结构化 ToolResult，先脱敏/限制文本，再以同一事务保存结果与 action.finished。事件失败使对应事实回滚。事务外才运行工具，避免持数据库锁等待网络或进程。

`ArtifactStore.capture_output` 输入二进制流、任务和可选动作 ID、限额，输出 CapturedOutput。循环每次最多读 65536 字节 → StreamRedactor 保留短尾匹配跨块秘密 → 预览与捕获分别计量 → 原子改名 → hash 检查 → 工件与事件事务登记。observed_bytes 是原始读入数量；ref.bytes 是脱敏后实际保存数量，二者不要求相等。

`capture_streams` 接收两个输出流和资源所有者的 wait/stop 回调；线程只是同时排空管道，不产生第二个 Agent Loop，也不执行仓库提供的命令。它们共享带 Lock 的 CaptureBudget，防止 stdout、stderr 各自占满一份动作额度。数据库预留控制任务总量；崩溃未释放预留保守占用配额，必须检查后处理。

`ReportBuilder.build` 从短事务快照得到 task/input/actions/events/approvals，再在事务外逐块校验文件。输出包含来源 hash、内容 hash 和问题清单。manifest 最后落位，.incomplete 标记仅在成功时删除。JSONL 读取器对损坏尾行和超长行报错，但任何 JSONL 都不能成为恢复或批准的事实源。

## 关键取舍与真实问题

- SQLite 是唯一真源；没有引入第二个事件服务或监控依赖。文件先落位再登记导致崩溃孤儿，这是明确可检查的边界，而不是谎称跨数据库/文件系统原子事务。
- 预览截断不等于捕获不完整：100 字节输出完整保存、只展示 4 字节时 complete 仍 true；捕获限制仅保存 16 字节时 complete=false，仍继续读取其余内容。
- 脱敏先于预览/磁盘/hash；必须考虑匹配跨块和脱敏占位符自身含有已知值的情况。显式已知值和结构化秘密字段不是识别所有未知秘密的保证。原始源码、输入和 patch 仍可能私密，默认只在本地。
- 审查发现可能重复预留同一动作额度，改为把未释放预留保守计入动作余额；清理数据库失败时保留主错误，不覆盖更早失败。
- 导出复制时仍执行脱敏和 hash 校验，避免初次检查与复制之间发生变化后把已知秘密写入新报告。敏感 patch 被扣留，保留 original_sha256，不伪装成可应用的脱敏原补丁。
- 早期 Ruff 报类型异常和 import 顺序问题，按实际接口修复；没有删测试、减断言或关闭 CI。命令执行、超时和独立验证的权威状态由后续 F007/F008 提供，本功能不靠日志文字认定修复成功。

## 测试与手动体验

```text
python -m pytest tests/unit/test_events.py tests/unit/test_artifacts.py tests/unit/test_evidence_faults.py tests/integration/test_evidence_capture.py tests/integration/test_evidence_transactions.py tests/integration/test_evidence_report.py -q
python scripts/verify.py --demo
mendtrace task export --task-id <ID> --managed-root <任务根> --database <控制面SQLite> --artifact-root <工件根> --output <不存在的新报告目录>
```

局部功能集 42 passed；完整回归及真实容器捕获结果见后续集中验收记录。默认无付费模型调用；合成进程用于验证输出与故障语义，不是模型修复率。

VS Code 断点建议：EventSink._append、TaskStore.begin_action、ArtifactStore.capture_output 的 consume、ReportBuilder.build。观察 sequence 在回滚后没有假记录、preview 与 observed_bytes 的差别、hash 变化后 verify 报错。练习只在临时目录修改捕获工件，重复导出不会覆盖旧结果。

## 面试问答

1. 为什么截断打印不解决内存问题？如果先 capture_output 全量读入，再切字符串，内存峰值已经发生；必须在读取时限额并持续排空。
2. 为什么 stdout/stderr 需要同时读取？一个管道满会阻塞子进程，若控制面只等待另一个流结束，可能死锁。
3. 为什么审计失败阻止新动作？没有持久意图无法区分未执行和已执行未落结果，恢复时可能重复副作用。
4. 工件 hash 能证明测试通过吗？只能证明字节一致，是否通过取决于可信命令、完整捕获和独立 Verifier；模型的成功文本不能替代。
5. 为什么 usage/验证未知不能写零或成功？未知描述证据缺口，零和成功是已测事实，混写会让预算或验收错误放行。
6. 原子改名与数据库能否一起 exactly-once？不能。保留可检查孤儿并先验证后登记，比登记一个不存在的“有效文件”更安全。

## 集中验收记录（2026-12-02）

首次完整回归 994 passed、1 failed、2 skipped、1 deselected；失败为工作区源码统计文档滞后，更新统计后该测试独立通过，完整第二轮执行中。业务断言与测试没有删除或降低。

第二轮 scripts/verify.py --demo 实际 995 passed、2 skipped（Windows POSIX mode/resource）、1 deselected（付费 live），319.81 秒；工程门禁、Ruff、compileall、pip check、离线 Demo 全部通过。首轮记录保留，远端 CI 门禁另核对。

真实 Docker Linux 合成捕获使用已有 Alpine 固定镜像 ID sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf，无网络、只读根、cap-drop、no-new-privileges 和资源限制。stdout/stderr 各实际读取 1048576 字节，总落盘 65536 字节，exit=0，evidence_complete=false；逐文件 hash 校验通过，容器已清理。该证据只证明捕获链路，不替代 F007 隔离或 F003/F008 恢复/验证验收。

sdist/wheel 构建、Twine 元数据、分发隐私排除检查通过；独立安装 wheel 后全部 60 个 Python 源文件逐字节一致，CLI/Session/资源回归 43 passed、1 skipped。默认 live 模型测试未启用，不调用付费 API；旧 HTTP 夹具 stderr 与 anyio 重写警告真实保留。

专门代码与测试质量审查覆盖短事务边界、动作关联/幂等、数据库失败零执行、捕获限额/排空、原子文件/孤儿、路径与硬链接、跨块脱敏、报告未知结论、旧 CLI/Session 兼容及 Public 敏感信息边界。源码提交历史扫描未发现秘密。完整功能远端 CI 尚待核验，不提前标记 COMPLETED。

最终路径审查进一步发现数据库损坏时 artifact ID 不能当输出文件名使用；改为 SHA256(ID).bin，原 ID 只作为 JSON 数据保留。新增 ../../outside 损坏 ID 负向测试，确认不会创建报告外文件。该修复单独局部验收后重新做完整回归及精确源码 CI，未把已知问题留给下游。

路径修复提交 818baa1178f9e0d87ace30cce646d8882a5c3930：相关负向组合23 passed；最终完整回归996 passed、2 skipped、1 deselected（299.21秒），全部verify检查通过。重建sdist/wheel及独立安装60源码一致/43通过1跳过再次通过。此前6aeaef1的CI 46801674721已15/15成功，但最终门禁以包含本修复的新源码CI为准。

额外真实Docker超时捕获：2秒超时、stdout中的秘密夹具脱敏，两个输出工件完整且hash有效；exit_code仍null、timed_out=true，按实际ID和owner标签核验后删除所属容器，确认不存在。完整输出不代表执行成功。

远端验收：源提交`a84d818ad41742b629c745079030edf46828d5ed`，[CI 46802942755](https://github.com/fuqiangwang123/MendTrace/actions/runs/46802942755)全15项通过（Linux/macOS/Windows × Python 3.10—3.13、lint、打包与工程门禁）。真实远端develop SHA已核对；main未合并。
