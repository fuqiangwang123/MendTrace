# F012 开发设计与验收记录

2026-12-03：按用户本轮授权开始完整 F012。前置 F003/F004/F005/F006/F008 已远端验收。
不涉及工作区既有未跟踪 evaluation/model_factory.py。

设计：在现有 SQLite 追加迁移，不改旧迁移校验；正文仅保存在修订表。
提案默认精确 commit；人工确认绑定修订及内容摘要，仓库级范围单独确认。
先过滤仓库、版本、状态、TTL和来源，再作确定性关键词排序。
更新生成未确认修订；删除清除所有修订正文，不复制正文至审计。
可选上下文沿用 F006 预算，不能改变工具权限和独立验证结论。
七个子任务分别局部验证和提交；最终运行全量、真实 SQLite、固定输入对照、适用 Docker 和远端 CI。
模型及强度运行时无法读取，记 UNVERIFIED；不调用付费 API。

## 知识背景、调用链与数据流

Session 保存对话，Memory 保存有适用范围、来源和人工确认的仓库知识，两者不互相自动转换。
CLI `memory propose`读取最多16KiB文本，MemoryStore写入候选和revision=1；
`confirm`要求人确认、预期revision、内容SHA256完全匹配后才能确认。
默认只适用精确commit；`--repository-scope`显式扩大到同仓库，稳定repository_id不依赖Worktree路径。

```mermaid
flowchart LR
  CLI[人工提案和确认] --> Store[SQLite条目和修订]
  Store --> Filter[仓库/版本/TTL/状态/来源过滤]
  Filter --> Search[显式关键词排序]
  Filter --> Provider[每轮重新校验冻结引用]
  Provider --> Budget[F006可选上下文预算]
  Budget --> Agent[原同步Agent]
  Agent --> Verify[原独立Verifier]
```

主要文件：`memory/store.py`管理事务和并发修订；`retrieval.py`先过滤后按关键词出现次数降序、ID及revision排序；
`sources.py`要求已verified任务、匹配版本的候选验证及真实完整工件；`context.py`每轮重新读取知识，
返回ContextAddition，内容以不可信user上下文进入预算，不成为工具权限。`tasks/controller.py`只挂载提供器，
原推理Loop与验证器不变。注入事件记录entry/revision/hash/来源，正文不复制到审计。

更新使用expected_revision防止旧写者覆盖，生成未确认的新修订；禁用立即停止召回。
删除把全部修订正文清空，开启SQLite secure_delete；检索直接读SQLite，无第二份正文索引。
到期过滤不需要等cleanup；cleanup将到期条目转expired并清空正文。外部导出、模型会话和历史备份需另外处理，
本功能不承诺全介质擦除。模型已经看到的内容无法撤回。

Python重点：事务contextmanager确保失败回滚；参数化SQL避免内容被当SQL；frozen dataclass用于可选上下文；
tuple保存冻结引用，SHA256绑定条目、修订和正文；有限长度输入控制成本。无需向量服务和额外依赖。

## 手动体验与断点

以下数据库应是已有本地控制面数据库，正文文件不得含凭据，命令不启动模型或目标仓库Shell：

```powershell
python -m mendtrace memory --database <control.db> propose --repository-id <registered-id> --commit <40-char-sha> --content-file <knowledge.txt>
python -m mendtrace memory --database <control.db> show <entry-id>
python -m mendtrace memory --database <control.db> confirm <entry-id> --revision 1 --content-hash <sha256> --human-confirmed
python -m mendtrace memory --database <control.db> search --repository-id <registered-id> --commit <40-char-sha> --query pytest
python -m mendtrace memory --database <control.db> delete <entry-id> --revision 1
```

人工来源标为manual；验证来源提案另传`--source-task`和`--verification-id`，不会自动生成或确认。
新任务TaskSpec.memory_refs填返回的reference_id，运行显式传`task run --memory <reference-id>`；
选择必须逐项匹配冻结输入。未传Memory时不召回；已失效引用不注入。
VS Code断点建议依次放在MemoryStore.confirm、retrieval.eligible、MemoryContextProvider.__call__、ContextAssembler.build。
观察输入revision/hash、SQL过滤结果、ContextAddition和dropped_sources，而非只看最终回答。

## 测试、失败和限制

前六单元局部验证13 passed：真实SQLite重启、确认、版本/仓库/TTL、排序、更新冲突、禁用/删除、
正文清除、共享预算、无模型调用、缺失验证来源拒绝。首次测试文件同名导致收集失败，已更名；
首次确认测试Ruff不通过，已修复并复验。首次Docker使用旧镜像invalid_runner_frame，两项失败证据保留；
改用当前源码重新构建的镜像重验。全量、Docker和远端CI最终结果另补，不将脚本模型视为真实模型效果。

集中验收补记：首轮全量1432 passed/68 skipped/1 deselected，3 failed均为旧测试对schema v7的固定预期；
更新为v8并增加24表断言，完整保留旧迁移checksum/任务/事件数据保留断言，60项针对性复验通过。
公开源码核心工程59项通过；公开wheel124个Python文件逐字节匹配，排除无关未跟踪文件；
安装wheel后Memory与资源57项通过（1条pytest插件重写warning），Build/Twine通过。
同一commit/测试/预算的无Memory及有Memory各verified，均2次脚本模型调用，验证来源工件损坏后停止召回。
公开源码深层路径评测3项失败保留；同源码/同断言的短根目录重试3项通过138.65秒。
最终公开源码全量回归、重启跨Worktree链路和远端CI仍以真实收尾补记为准。
重启跨Worktree链路已通过：公开源码镜像Docker最终测试1 passed48.03秒；
同时覆盖无/有Memory两次独立verified、确认来源知识、重启、另一Worktree召回及工件损坏后的过滤。
公开源码最终完整回归已通过：`python scripts/verify.py --short-temp --demo`，
1438 passed/67 skipped/1 deselected，762.24秒；工程检查、Ruff、compileall、pip check及离线Demo全部退出0。
环境为本机Windows/Python3.11，使用项目现有.venv在独立短路径公开源码副本运行；
67项跳过包含需显式Docker镜像的用例及Windows缺少resource模块，Docker验收另行实际执行，未用跳过冒充隔离通过。
安装包及公开源码检查均排除了原工作区已有的无关未跟踪模块；原文件原地保留。
首次远端Docker作业因新增测试路径在YAML中多缩进被折叠为独立Shell命令失败，
已统一缩进，并实际解析YAML确认单条完整pytest命令含新测试及require-docker标志；修复后重新验CI，不删测试。
最终精确源码ae5db00已普通push develop，CI47051975006全部16作业成功；
三OS及Python3.10—3.13矩阵、包和静态检查通过，指定Docker92 passed143.18秒。
最终状态为F012完整验收通过；系统检查与20道项目问答另见system-acceptance.md。
全部功能系统收尾：8个冻结合成任务全部准入、全部verified，16次脚本模型请求，24动作，0工具失败，
报告复算evidence_issues为空；包含准入总耗时338.437秒，不声称真实模型效果。

## 面试问答与独立练习

1. 为什么会话摘要不是长期知识？摘要不具备独立确认、适用版本和删除生命周期。
2. 为什么先过滤再排序？避免高关键词得分把跨仓库或过期条目召回。
3. 怎么防止模型自动永久写入？产品没有Memory确认工具，控制面明确确认当前revision和hash。
4. 删除为何不只改status？旧修订正文也可能泄漏；本实现清空全部正文且无派生正文索引，备份另外处理。
5. Memory能否授予测试文件写权限？不能；可选上下文不修改SQLite任务事实、策略或独立验证。

练习：在临时数据库创建两条不同commit知识，确认后分别检索，更新一条并验证旧引用失效，再删除并查询修订表正文。
