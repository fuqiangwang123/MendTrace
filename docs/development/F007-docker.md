# F007 Docker 执行后端与资源生命周期

## 实施设计

沿用阶段七：Windows 控制面、SQLite 真源、Docker Linux 执行面。只实现一个真实 DockerBackend；Fake 只测逻辑，缺引擎/镜像/挂载能力返回 blocked，不在宿主回退执行目标代码。

按唯一队列 .1只读doctor → .2固定可信镜像 → .3只读基线及允许候选覆盖/路径 → .4可信Worker/登记命令 → .5双流工件/超时取消 → .6资源归属与恢复检查 → .7真实限制负向验收。所有工具实际操作经Backend；模型只引用command_id，不能提交任意Shell或Docker参数。

Worker安装到固定镜像可信目录，用python -I启动，候选目录不能shadow模块。基线复制时排除.git/.env/控制状态，整体只读；仅允许文件/目录独立覆盖可写，保护资产交叠拒绝。容器非root、无网络、只读根、cap-drop、no-new-privileges、有限CPU/内存/PIDs/tmpfs；不挂载Docker socket、个人目录或控制DB。可信构建依赖安装与业务运行禁网分开记录。

容器/动作归属和意图先入SQLite，实际资源ID及owner/task/input/generation标签必须核验；超时/取消仅清理匹配本任务的实际ID，不用全局prune或按模糊名称杀进程。命令stdout/stderr接F005流式捕获，Docker诊断不能伪装成正常工具输出。

文件编辑复用原唯一匹配/UTF8/EOL/原始字节算法，Worker只返回结构化事实；Windows单文件bind不支持把原子rename当作写入挂载点的方法，需要明确保留写前hash、备份与未知窗口，不宣称外部文件/SQLite跨系统原子性。独立验证使用另建干净环境，不能复用候选容器状态。

已完成环境预检：Docker Linux 29.10.1连通，Python基础镜像实际摘要7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34已缓存；只读基线+单文件可写覆盖、非root与无凭据继承在临时夹具验证有效。这只是环境准备，不表示本功能已实现或验收。

## 当前实现与局部验证

F007.1：DockerCLI显式查PATH绝对目录或可信exe，不使用Windows隐式cwd搜索；只接受本地unix/npipe端点并固定实际endpoint，不继承模型Key或DOCKER_HOST。doctor只读context/version/image inspect，拒绝远端或Windows引擎、可变镜像tag、缺镜像和坏元数据；不安装、不pull、不启动容器。isolation_verified固定false，不能把doctor成功写成限制验收。

doctor/原CLI组合91 passed，Ruff通过；真实python -m mendtrace doctor返回desktop-linux、Linux 29.10.1、available=true、isolation_verified=false。修正__main__传播main返回码，缺Docker时模块与console同为exit2，不虚假exit0；旧CLI/Session回归保持。实际受控文件/命令后端尚待后续子任务实现。
