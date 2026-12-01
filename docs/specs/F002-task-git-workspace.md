# F002 任务契约、Git基线与独立Worktree

状态：F002.1—F002.5及完整功能门禁均COMPLETED；最终本地回归、安装包及远端15项CI验收通过，证据见唯一任务队列。优先级：P0。旧编号：F01。前置依赖：F001。

## 1. 功能编号及名称

F002。把自由文本编码请求规范为有版本、有范围、有归属的仓库任务。

## 2. 功能需求

输入本地Git仓库、完整Commit、Issue快照、允许修改范围和可信Profile引用；创建任务托管副本，输出可追溯patch，不改用户源文件。


### 已批准的增量要求（2026-11-30）

补充PACK-F05：预期旧内容/hash、多文件全部前置条件预检、CRLF/混合EOL与二进制拒绝、并发用户编辑冲突、完整patch与diff预览。撤销仅限已证明归属且当前hash吻合的文件；不承诺跨文件原子性。

公共开发、Git、安全和学习交付统一见 [workflow](../development/workflow.md)；逐条来源见 [需求映射](../development/requirement_mapping.md)。原第20–24节与上述补充均是验收要求；实施与验收状态以唯一任务队列为准。

## 3. 实际工程问题

避免修错版本、把已有dirty内容当Agent贡献、覆盖用户文件或清理错目录。Worktree仅隔离版本工作副本，不是执行沙箱。

## 4. 用户使用场景

指定一个失败Commit，只允许改src/pkg/calculator.py；用户源目录有笔记或改动时先报告，默认阻止混入，可明确忽略dirty而只用Commit。

## 5. 原项目已有实现

`../../mendtrace/cli.py` 的cwd/斜杠命令与diff路径展示；`tools/edit.py`局部diff。没有任务Git基线/Worktree主链。

## 6. 当前实现不足

普通目录无稳定仓库身份和归属；局部文本diff不是可应用的完整Git patch；未提交内容与任务产物未分开。

## 7. 参考项目及具体源码

[OH WorktreeManager](https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/swarm/worktree.py)（MIT）的create/list/remove；[aider GitRepo](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/repo.py)（Apache-2.0）的dirty/diff检查。机制参考，不复制强制分支重置、自动提交或共用venv。

## 8. 技术选型及替代方案

Git CLI argv+标准库subprocess；替代GitPython或整目录复制。选择托管Git缓存+detached Worktree，保留版本语义且不依赖第三方Git库。

## 9. 推荐方案与理由

先只读检查源仓库，在应用管理区以无hardlink方式建立独立Git缓存，再从缓存创建任务Worktree。Git使用可信配置/空Hooks目录，避免目标属性过滤器触发宿主代码。不直接在references建任务Worktree。

## 10. 新增文件

现有 `../../mendtrace/tasks/spec.py`；同工程repository/git.py、workspace.py、patch.py、editing.py；tests/unit与tests/integration中对应测试，详见../development/F002-task-workspace.md。

## 11. 修改原有文件

mendtrace/repair_cli.py提供离线task入口；原cli保留chat并路由task，不让全局chdir成为任务身份真源。测试使用独立临时Git仓库；原参考源码不改。

## 12. 核心类、函数及接口

load_task_spec(path)->TaskSpec；inspect_repository(repo_path,base_commit)->RepositorySnapshot；prepare_workspace(snapshot,task,manager_root,profiles=trusted_catalog)->WorkspaceHandle；build_patch(workspace,allowed_paths)->PatchArtifact；cleanup_workspace(handle,keep_artifacts=True)。

## 13. 主要数据结构

TaskSpec：schema_version/task_id/source_type/issue_snapshot/repository_id/base_commit/allowed_write_files/allowed_write_dirs/protected_paths/execution_profile_id/verification_profile_id/budget_limits/skill_refs/memory_refs。Snapshot包含完整SHA、tree清单、初始dirty摘要及hash；Handle含owner/root/cache/基线。敏感源路径不写公开样例。

## 14. 完整调用流程

JSON解析校验→源Git检查→解析完整Commit→dirty策略→检查tree布局/大小→托管缓存→detached Worktree→冻结任务清单→后续候选修改→导出基线diff→逐路径检查→patch哈希。F003接入持久化。

## 15. 与原模块关系

Agent只看到任务描述和虚拟仓库根；Tools后续经PathMapper访问；LLM不执行Git管理；Context注入固定Commit和范围。原Checkpoint仍是文件撤销，不能替代Git基线。

## 16. 新功能依赖

F001提供错误/结果契约。F003存任务，F004消费范围，F007消费快照，F008应用patch，F011使用稳定仓库身份。

## 17. 实现步骤及独立子任务

F002.1 JSON契约；F002.2只读Git检查；F002.3托管缓存及Worktree；F002.4diff/新文件导出；F002.5归属与保留/清理。先做临时夹具，不能拿学习参考仓库做可写演示。

## 18. 异常与边界

拒绝无Commit、缺对象、未处理submodule、symlink、Windows/Linux大小写冲突、越界路径及保护范围交叠。未提交输入快照不在v1，不能悄悄包含。新文件必须从允许目录纳入patch，二进制修改不支持并明示。

## 19. 权限与安全

仅本地仓库导入，无远程凭据获取；不自动commit/push/checkout源分支。临时目录带owner标记，删除前校验绝对根和任务归属；失败保留证据，禁止force清理未知目录。Git元数据和env不进入执行快照。

## 20. 单元测试

TaskSpec缺项/路径规范/Commit解析；dirty策略；patch包含新增文件但拒绝保护路径；仓库身份不因Worktree路径变化。

## 21. 集成测试

临时仓库两个Commit/两个任务，检查Worktree独立；源dirty字节不变；patch在相同基线干净应用并匹配候选内容。

## 22. 回归测试

原文件读改、CLI chat cwd语义与局部diff继续通过；Git命令失败不影响旧Session。不会修改原参考repo任何文件。

## 23. 手动体验

实现后 `mendtrace task validate --spec <任务文件>`，再 `mendtrace task create --spec <任务文件> --repo <临时仓库> --profiles <可信Profile目录文件>`；查看完整SHA/dirty说明；导出patch比对。命令已实现；完整说明、边界与测试入口见../development/F002-task-workspace.md。

## 24. 可执行验收标准

- F002-A1：每任务固定完整SHA和输入hash，两个副本互不覆盖。
- F002-A2：源目录内容/dirty保留，默认拒绝dirty混入。
- F002-A3：补丁含允许新增文件，越界/二进制/非法布局拒绝。
- F002-A4：无自动提交、推送、强制分支重置；清理不越任务根。

## 25. 重要技术知识

Git对象、Worktree、diff/patch、新文件、路径归属和可复现输入。

## 26. 技术面试价值

解释Worktree和沙箱的不同、如何保护dirty改动、为何仓库副本与输入版本必须有明确关系。
