# F002学习：冻结任务输入、隔离Git副本与可追溯补丁

## 功能背景和实际用途

修复请求需要回答“修哪个版本、允许改哪里、补丁来自谁”。直接在用户目录改文件，容易把用户草稿混入结果，
也难以保证撤销和清理只影响本任务。F002把本地请求冻结为TaskSpec，从完整Commit建立托管副本，再导出完整patch。
这是MendTrace在上游通用chat内核之上的增量工程；保留上游MIT许可和同步Loop，未重写Agent框架。

本功能只提供离线任务准入、Git副本、受预期hash保护的文本编辑、工件和归属管理。
CLI不会开始模型推理、执行目标测试或自动提交目标仓库；原chat仍是宿主通用模式。
Worktree隔离版本副本，不隔离进程权限。SQLite任务真源归F003，统一工具策略归F004，
Docker执行和独立验证归F007/F008；这些技术要求保留，不能把F002通过当作它们已经实现。

## 输入、输出和关键知识

输入：本地Git根、完整40位小写SHA、Issue文本快照、允许文件/目录、保护路径、可信Profile ID和可选预算/上下文引用。
输出：TaskSpec及输入SHA256、仓库Snapshot、带owner的WorkspaceHandle、完整patch和SHA256、编辑/撤销记录。
source_type支持issue/local_issue/test_failure/ci_log，含义是本地快照来源，不会自动联网获取Issue。

| 数据 | 作用 | 不承担的职责 |
| --- | --- | --- |
| TaskSpec | 版本化、不可变输入和范围；canonical JSON计算input_hash | 不接收Shell命令、镜像或挂载配置 |
| ProfileCatalog | 显式控制面登记的execution/verification ID集合，拒绝未知ID | 不是Docker Profile执行器，不自动信任目标配置 |
| RepositorySnapshot | 完整SHA、Git tree路径/mode/blob/size、dirty事实摘要 | 不导入用户未提交内容 |
| WorkspaceHandle | 托管根、checkout、独立缓存、owner、基线和输入hash | 单独拿到handle不意味着有删除权限 |
| PatchArtifact | 完整diff、允许改动路径和内容SHA256 | 不代表测试通过或修复正确 |

Git对象SHA1用于匹配Git blob身份；任务与工件用SHA256。二者用途不同，不把代码行数或hash当成模型效果指标。
full SHA避免分支移动导致输入漂移；canonical JSON固定键序和分隔符，确保相同输入得到相同hash。

## 实际架构及调用链

```mermaid
flowchart LR
    A[task JSON与可信Profile目录] --> B[TaskSpec校验与输入hash]
    B --> C[只读源仓库准入]
    C --> D[无hardlink独立bare缓存]
    D --> E[detached Worktree与原始blob物化]
    E --> F[预期hash保护的候选编辑]
    F --> G[临时索引及对象库导出patch]
    G --> H[工件hash与归属记录]
```

1. [tasks/spec.py](../../mendtrace/tasks/spec.py)：load_task_spec/task_spec_from_dict拒绝未知字段、重复JSON键、
   非完整SHA和不规范路径。frozen dataclass、tuple、MappingProxyType防止传入列表/预算字典被外部再修改。
   relative_path拒绝绝对路径、点段、重复分隔符、反斜杠、Windows设备名和ADS冒号；保护路径比较兼顾大小写。
2. [repository/git.py](../../mendtrace/repository/git.py)：inspect_repository核验真实Git根、common Git目录、Commit对象、
   tree布局和资源上限；拒绝submodule、symlink、junction/reparse point、大小写冲突、alternates和partial clone。
   repository_id基于common Git目录，源仓库的linked Worktree移动入口不会变成另一个仓库身份；独立克隆是新Git身份，
   托管任务通过冻结Snapshot记录原仓库身份。
3. [repository/workspace.py](../../mendtrace/repository/workspace.py)：prepare_workspace再次核验Snapshot，
   在源仓库之外独占预留task_id，clone --bare --no-hardlinks，再建detached --no-checkout Worktree。
   read-tree只建索引；逐个cat-file读取固定blob并直接写字节，不经过checkout/smudge过滤器。
   owner记录输入、Snapshot、可信ID目录hash、缓存清单和资源生命周期；它不替代F003的SQLite任务状态真源。
   verify_handle每次使用前检查归属和完整性。
4. [repository/editing.py](../../mendtrace/repository/editing.py)：apply_changes先预检整个批次的范围/hash/旧文本唯一匹配，
   再创建备份和journal。每次写前重新检查，atomic_write在同目录暂存、fsync、replace；保留原POSIX权限和CRLF。
   revert_changes只处理已证明写入、当前hash及权限仍吻合的文件，不使用reset --hard或覆盖用户后续编辑。
5. [repository/patch.py](../../mendtrace/repository/patch.py)：build_patch比较基线与候选原始字节，纳入允许新增及删除文件，
   拒绝范围外/保护路径/二进制或非UTF8修改。临时索引和临时对象库生成带完整blob ID的Git patch；禁用ext-diff/textconv，
   导出前再检查路径、字节和可执行位。输出patch.diff/patch.json，包含SHA、输入hash、基线和变更路径。
6. [repair_cli.py](../../mendtrace/repair_cli.py)：validate/inspect/create/show/export/cleanup。
   [cli.py](../../mendtrace/cli.py)在加载模型Config和chat前路由task；不修改进程cwd作为任务身份。

数据流：原始Issue/参数→不可变TaskSpec→只读Snapshot→独立缓存/Worktree→候选字节→临时Git索引→patch工件。
控制流：可信CLI调用管理接口；目标文件、Issue和Profile引用不授予额外执行权限。

## 两个关键实现的读法

TaskSpec.input_hash实际计算的是：

```python
digest(canonical_json(self.to_dict()).encode("utf-8"))
```

to_dict将只读字典和tuple转换为JSON形状；canonical_json排序键并禁止NaN。hash包含完整任务输入，
Issue另有issue_hash。预算中的null保留未知，不偷偷当零；这里只冻结预算，不虚称已经有F005模型预算治理。

编辑的顺序是“全量前置检查→记录备份/预备状态→逐文件复查→写入→更新journal”。例如src/a.py的预期hash不匹配，
即使另一文件替换合法，也不写任何文件；如果第一份已写完后用户才改第二份，则保留第一份已写结果及第二份用户内容，
记录PARTIAL_OR_FAILED。可撤销已证明的第一份，不重放未知写操作。这个设计不是跨文件事务，也不承诺消除所有OS级TOCTOU。

CRLF输入先按LF做匹配，再恢复原换行；混合EOL、孤立CR、NUL及非UTF8拒绝，避免无意把整个文件格式化。
旧文本必须恰好匹配一次；new文件要求expected_sha256=None且旧文本为None。

## Git与路径安全取舍

Git使用argv而非Shell字符串；固定关闭hooks、fsmonitor、全局/系统配置、replace/grafts、交互认证和任意网络协议。
源dirty检查不运行可能触发clean filter的status，而是读取索引和HEAD tree并比较磁盘原始blob hash。
因此autocrlf/属性规范化可能被保守判dirty；需要明确ignore-dirty才只导入Commit，不降低为隐式混入。
源分支、索引、tracked draft及untracked笔记保持不变；不自动在目标仓库commit/push。

托管缓存不复制源hooks/config；候选blob导出写临时对象库，失败导出不会把缓存变成“未经记录的修改”。
Windows Python3.10/3.11缺少Path.is_junction时，使用lstat的reparse标志。
候选和管理区拒绝链接/escaping ancestor；候选hardlink拒绝，防止把外部文件当成可编辑候选。
缓存完整清单每次复核，代价是O(缓存字节数)；v1用文件数/字节数准入上限控制，不宣称已做性能优化。

清理先完成所有路径、归属、基线及可选工件删除hash检查，再写CLEANUP_STARTED，最后移除本任务资源。
候选dirty、ignored用户文件、未知Worktree、缓存或工件篡改均拒绝清理；不使用force。
中断记录CLEANUP_FAILED并保留证据，下次不自动重复未知副作用；show仍能看保留的审计状态。
默认保留patch和审计清单。Windows Git对象可能只读，仅对已经核验归属的待删除文件增加写位，不修改系统安全设置。
这些控制不把宿主Worktree提升为安全沙箱；目标代码执行仍必须等待Docker路径。

## 真实开发问题和解决办法

- 原型的工件检查在删除Worktree后执行：改为所有前置条件先检查，并测试工件被用户修改时checkout/cache均保留。
- 普通status会隐藏ignored文件：清理比较完整原始文件集合和固定blob，未知笔记不删。
- 仅检查文件hash不足以保护撤销：journal加入独立记录hash，并检查POSIX mode，篡改journal或用户后续改权限都拒绝。
- 临时对象库实现中遗漏向hash-object传递隔离环境，失败导出污染缓存：补上extra_env，加入并发失败后可安全重试测试。
- Git的C字符串不支持JSON的Unicode转义：路径保留UTF8字符，兼容中文Windows用户名；不打印目标Git stderr或敏感配置。
- 原型测试依赖Windows默认GBK读取JSON：显式UTF8，保留状态断言；原来恒真的仓库身份断言替换为实际common-dir验证。

## 测试、运行和断点

```text
python -m pytest tests/unit/test_task_spec.py tests/unit/test_repository_inspection.py -q
python -m pytest tests/integration -q
python scripts/verify.py --demo
python -m mendtrace task --help
```

完整入口：

```text
mendtrace task inspect --repo <临时Git根> --commit <完整40位SHA>
mendtrace task validate --spec <任务JSON> --profiles <可信目录JSON>
mendtrace task create --repo <临时Git根> --spec <任务JSON> --profiles <可信目录JSON> --managed-root <源目录之外的管理区>
mendtrace task export --task-id <任务ID> --managed-root <同一管理区> --preview
mendtrace task show --task-id <任务ID> --managed-root <同一管理区>
mendtrace task cleanup --task-id <任务ID> --managed-root <同一管理区>
```

占位符必须替换，仓库身份先用inspect获得。可信目录形状为
`{"execution":["exec-v1"],"verification":["verify-v1"]}`，由调用者显式提供，不能自动搜索并信任目标repo中的同名文件。
TaskSpec具体字段见spec.py与test_task_spec.task_input；此目录只登记ID，尚不执行命令。
validate未提供--profiles只验契约并输出profiles_resolved=false；create必须解析可信ID。
源码断点：TaskSpec.__post_init__、inspect_repository、prepare_workspace、verify_handle、apply_changes、build_patch和cleanup_workspace。

测试以真实临时Git仓库验证两个Commit/两个任务、源dirty保留、无hardlink导入、完整patch的git apply --check/实际apply、
新增/删除/CRLF、坏布局、恶意clean/smudge filter及Hook canary、所有权篡改、失败清理、并发编辑/导出、受保护撤销和CLI生命周期。
平台可执行位检查在Windows不适用，由Linux/macOS CI覆盖；付费模型测试默认排除。集中验收的实际结果在后续记录中追加，
不预填测试成功或真实模型修复率。Docker/SQLite对本功能离线准入链不适用，对后续正式功能仍为硬要求。

## 面试问答和独立练习

1. Worktree和容器有什么区别？前者共享Git对象并给出独立checkout，进程仍有宿主权限；后者提供执行边界，后续必须独立实现并验证。
2. 为什么先独立bare缓存？避免用户源工作区Git元数据被任务管理写入；--no-hardlinks避免对象和源共享可写inode。
3. 为什么不用git status判断源dirty？它可能执行仓库配置的clean filter；读取原始索引/blob更保守，代价是CRLF规范化可能误判dirty。
4. 新文件如何进入patch？建立含全部候选文件的临时索引，用原始字节hash-object和update-index，再对固定基线diff；普通未暂存diff会漏untracked。
5. 为什么撤销需要当前hash？否则用户后续编辑会被旧备份覆盖；还要核验task owner、journal、备份和权限，不只看文件名。
6. 多文件预检是否就是事务？不是。预检可阻止一开始就不满足条件的批次；写入期间仍可能冲突，必须记录已写子集并保留现场。
7. 如何防止错误清理？绝对根及owner核验、完整缓存清单、候选必须回到干净基线、所有工件前检、无force，失败状态不自动重放。

练习：运行集成测试观察patch中新增和删除文件；在临时任务候选写入“user draft”，确认cleanup拒绝。
再为两个文件构造一个错误预期hash，观察整个预检阶段零写入。不要在原学习参考仓库做可写演示。

## 正式验收条目与证据

| 标准 | 实际验证 |
| --- | --- |
| F002-A1 固定SHA/hash及独立副本 | test_task_spec、test_two_commits_and_workspaces_are_independent_and_no_hardlinks及真实common-dir身份测试 |
| F002-A2 源dirty保留 | 源HEAD/索引原始字节/tracked草稿/untracked笔记前后相等，默认拒绝及明确ignore-dirty测试 |
| F002-A3 完整允许范围patch | 真实git apply --check --index及apply后字节一致，新增/删除/CRLF/属性显示场景，越界/二进制/坏布局负例 |
| F002-A4 安全Git及清理 | Git argv审查、Hook/filter canary零执行、owner/cache/frozen输入篡改、清理前检、ignored文件及失败状态测试 |

## 集中验收记录（2026-12-01）

Windows Python3.11，scripts/verify.py --demo：694 passed、2 skipped（POSIX可执行位、resource）、1 deselected（live）。
补充的.gitattributes文本补丁实际apply测试单独1 passed，未修改实现。完整命令/JUnit保存在本地忽略目录。
Ruff、compileall、pip check、工程门禁及离线demo通过；sdist/wheel、Twine及分发隐私检查通过。
独立wheel环境39个Python源码逐字节一致，旧入口及新task validate/--help通过；资源测试43 passed、1 skipped，
保留anyio已导入重写警告及原HTTP测试服务stderr诊断。没有删测试、降断言或停用工作流。
代码/测试质量审查覆盖需求、异常、并发、资源释放、路径/命令风险、敏感输出和旧接口兼容；修复见上文真实问题。
此前集中验收记录的远端门禁待核验，当前最新成功回执见下文；Docker、SQLite和真实Agent Evaluation后续按原依赖实现。

最终源码追加验收：补上仅带remote.*.promisor标记的部分克隆拒绝，相关34项通过；
再次完整运行scripts/verify.py --demo：696 passed、2 skipped、1 deselected（205.87秒），所有工程/静态/依赖/离线演示检查通过。
重新构建并验证最新wheel，39源码一致及离线task入口通过，资源测试43 passed、1 skipped。
最终本地证据在忽略的验证目录，最新远端结果见下方回执。

远端验收：源提交`eb11459e124a807d7679d7390438184cb91dd895`，[CI 46637153766](https://github.com/fuqiangwang123/MendTrace/actions/runs/46637153766)全15项通过（Linux/macOS/Windows × Python 3.10—3.13、lint、打包与工程门禁）。真实远端develop SHA已核对；main未合并。
