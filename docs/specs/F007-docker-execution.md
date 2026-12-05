# F007 Docker执行后端与资源生命周期

状态：模块已实现，正式功能历史验收见唯一任务队列；本轮独立Docker复验92项通过，证据见 docs/audit/TEST_VERIFICATION.md。正文中的未来/未实现叙述保留设计时点语义。优先级：P0。旧编号：F04。前置依赖：F001、F002、F003、F004、F005。

## 1. 功能编号及名称

F007。将受控文件操作与登记命令放入本地Docker Linux执行面，统一超时、取消和资源回收。

## 2. 功能需求

宿主控制面不直接运行目标代码；执行容器无模型密钥/网络；挂载范围与任务权限一致；超时/取消关闭本任务资源，不静默宿主回退。


### 已批准的增量要求（2026-11-30）

补充PACK-F04/F05/F12：真实进程树回收、输出上限、Windows路径/挂载与权限差异须实测；模型不能请求任意shell。编码/EOL共用工具算法；Docker缺失为blocked，Fake通过不能替代容器验收。

公共开发、Git和安全要求见 [workflow](../development/workflow.md)；逐条来源见 [需求映射](../development/requirement_mapping.md)。原第20–24节与上述补充均是验收要求；实现状态以任务索引和当前代码为准。

## 3. 实际工程问题

危险命令正则不能限制pytest执行的代码，路径检查不能阻止Shell绕行，普通线程超时不能保证子进程回收。需要系统边界与生命周期证据。

## 4. 用户使用场景

目标测试死循环、写保护文件或大量输出，任务受限停止，控制数据库和个人文件不暴露；Docker缺失返回blocked而非继续本机运行。

## 5. 原项目已有实现

`../../mendtrace/tools/bash.py`的timeout/展示截断；shell.py的Windows Git Bash；文件工具直接Path访问；hooks/MCP有各自超时。

## 6. 当前实现不足

无强制执行环境、捕获可能无界、无任务容器所有权；文件和Shell不在同一边界；超时未证明整棵进程树退出。

## 7. 参考项目及具体源码

[OH DockerSandboxSession](https://github.com/HKUDS/OpenHarness/blob/6007fcc371541e3d37fc617965378b532e194698/src/openharness/sandbox/docker_backend.py)：_build_run_argv/start/exec_command/stop，MIT。借鉴无网络和资源参数，不搬多后端/终端框架，不把域名配置误称Docker已执行。

## 8. 技术选型及替代方案

Docker CLI+subprocess参数列表，镜像内可信Python Worker；替代Docker SDK、srt、远程Linux。用户已选择本地Windows控制+Docker执行，不迁WSL开发、不引入第二真实后端。

## 9. 推荐方案与理由

仅一个DockerBackend，FakeBackend只测逻辑。依赖预构建固定镜像，运行禁网；Worker安装到只读可信目录，`python -I`隔离启动，候选目录不能shadow控制模块。复用原文件算法的结构化路径，不复制两份工具。

## 10. 新增文件

未来 `../../mendtrace/execution/base.py`、docker.py、paths.py、worker.py、commands.py；工程docker/Dockerfile.executor；tests/unit/test_docker_argv.py、tests/integration/test_docker_execution.py。

## 11. 修改原有文件

未来dispatcher路由backend；文件/search工具接结构化共用算法；bash在受控模式映射登记命令；lifecycle注册资源回收；repair_cli加入doctor。chat保留原宿主Shell。

## 12. 核心类、函数及接口

ExecutionBackend.start/execute/inspect/cancel/close；DockerBackend；PathMapper.to_container/from_virtual；CommandRegistry.resolve(command_id)。Worker仅有限stdin JSON操作，校验协议版本、长度、action ID；不接任意模块名或宿主路径。

## 13. 主要数据结构

ExecutionProfile(image_digest,resources,mount_plan,commands)；ResourceHandle(task_id,container_id,owner_label,state)；Operation(type,args,virtual_cwd,deadline)；ToolResult及capture引用。命令固定argv，不能从任务文本拼shell。

## 14. 完整调用流程

doctor检查引擎/镜像→校验Profile和路径→生成只读基线+允许候选覆盖挂载→启动本任务容器→Worker文件操作或登记命令→流式证据→结果→正常close或超时/cancel终止本任务容器→核验已停止。验证容器另建，不复用候选状态。

## 15. 与原模块关系

Agent不关心Docker细节；Tools仍提供相同业务能力；LLM在控制面；Context只接预览；Worker的Checkpoint目录在独立临时区，不挂载宿主状态。所有受控实际文件访问和命令均经backend。

## 16. 新功能依赖

依赖契约/Worktree/资源状态/策略/捕获。F006可独立开发；F008必须用此真实后端；F003恢复Inspector读取资源归属。无Docker不阻塞G0和纯逻辑功能。

## 17. 实现步骤及独立子任务

F007.1只读doctor；.2固定镜像/版本；.3挂载和PathMapper；.4 Worker/命令协议；.5流捕获/超时/cancel；.6资源inspect与恢复；.7真实限制负向测试。不得自动安装Docker、启用WSL或改系统。

## 18. 异常与边界

引擎缺失/daemon断开/镜像不存在/挂载拒绝/OOM/timeout/协议坏结果分别分类。初值1CPU、1GiB、128pids、tmpfs256MiB、命令120秒；实际配置和能力入报告。Windows挂载只读或覆盖能力不满足则blocked，不放宽为全目录可写。

## 19. 权限与安全

无网络、非root、只读根、cap-drop、no-new-privileges；不挂载Docker socket/.git/.env/个人目录/控制DB。基线只读，写文件/目录独立候选副本；与保护资产交叠拒绝。容器不是任意恶意仓库安全保证，资源参数须真实验证。

## 20. 单元测试

argv无shell注入、敏感env不传、mount计划保护交叠、路径Windows→POSIX映射、错误分类、归属标签和只清理本任务ID。

## 21. 集成测试

真实Linux Docker运行文件工具与固定pytest命令；测试禁网/保护路径/读凭据失败、大输出、子进程超时/取消、OOM、残留容器检查。CI指定Docker任务缺环境应失败而非skip成功。

## 22. 回归测试

原edit唯一匹配/EOL/read切片/glob/grep在Worker夹具中保持；chat的Git Bash行为单独回归；Fake测试不冒充真实隔离验收。

## 23. 手动体验

实现后 `mendtrace doctor` 查看能力；运行临时合成任务，执行中task cancel，核对容器ID已停止及工件保留。Docker缺失预期blocked，不安装/配置系统。

## 24. 可执行验收标准

- F007-A1：模型Key/控制DB/用户目录在容器不可读，保护路径不可写。
- F007-A2：禁网及资源约束真实生效，命令不经任意Shell。
- F007-A3：超时/取消后本任务进程与容器停止，无误杀其他容器。
- F007-A4：Docker/挂载失败明确blocked，无宿主执行回退；记录镜像摘要和实际约束。

## 25. 重要技术知识

控制/执行分面、容器挂载、资源限额、进程生命周期、跨平台路径和协议隔离。

## 26. 设计取舍与解释

解释为什么只把Bash放进Docker仍不够、如何避免候选代码shadow Worker、取消如何覆盖子进程。
