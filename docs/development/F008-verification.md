# F008 受控修复与独立验证

## 实施设计（尚未实现）

沿用同步Agent.chat，TaskController负责准入、失败基线、有限修复反馈和终止；没有第二个推理Loop。SQLite为唯一任务与验证事实源，模型文本不能写verified。前置F007完整远端门禁通过后实施，F003.6依赖本功能的恢复收尾不提前完成。

依唯一队列：.1严格VerificationProfile/VerificationResult/verdict矩阵；.2同一固定镜像失败基线；.3测试/config/runner及case IDs冻结；.4仅允许patch的新环境重建；.5可信pytest runner/JUnit；.6Controller与原Agent/预算客户端；.7取消/故障恢复；.8错误补丁/零收集/skip/集合变化/资产篡改/假完成话术负向验收。每子任务本地提交；完整功能全量回归、Docker/SQLite/评测/中文学习后Push与CI。

独立验证环境从F002冻结Git对象重新建立，不复用候选缓存、临时文件、用户配置或原仓库当前工作区；仅应用已校验路径/hash的patch。测试及配置只读，可信runner在候选路径加入前加载pytest，禁插件自动发现，固定测试ID集合。逐项检查目标失败/原通过项、测试资产/runner/config hash、JUnit完整性、实际退出码、工件完整性与取消CAS。零测试、skip/xfail、重复/变化的集合、坏XML、超时和缺证据不能verified；Python恶意实现能干扰同容器测试进程的限制必须明确，不宣称绝对oracle。

Verifier专用执行能力与Agent工具分开；共享同一真实DockerBackend实现，验证backend不可注册进Agent dispatcher。验证动作独立关联任务/action/resource/profile/patch/image；结果和最终状态在SQLite事务中CAS提交，取消或用户并发修改先赢时不得标verified。恢复先观察资源，不重放未知副作用。

先用标准补丁与错补丁验证验证器，再接脚本Agent；所有开发测试默认离线，本地Docker不调用付费模型。完整记录各阶段真实失败，不删测试或降低断言。


F008.1当前设计/实现：不可变VerificationAsset/Profile/TestOutcome与纯judge_verdict，不接受模型完成文本。固定case IDs/预期基线失败/资产/镜像/runner/config hash共同冻结；所有目标通过且退出0、集合一致且证据完整才返回verified候选判定，真正任务状态仍需后续Verifier事务写入。基线必须精确复现预期失败，其余原通过项不能回归；skip/xfail/xpass/error/集合变化/缺工件/错误身份/空patch/退出码不符均拒绝。取消优先。

验证命令不允许Profile登记自定义argv：后续Verifier通过同一个DockerBackend的verification专用能力运行固定可信模块；冻结Profile JSON以独立只读文件挂载到镜像固定控制槽，不用命令行嵌套Profile JSON、不给Agent改命令或配置的入口。验证backend不能装配进Agent Dispatcher。容器中候选、配置与Profile只读，结果走有限结构化输出和原工件通道。

TDD首轮因为尚无verification模块而真实collection error；实现后26项矩阵测试通过。专门审查补充非法集合元素、禁止自定义验证命令、整体Profile字节上限；修正后重测再本地提交，不提前标完整功能完成。
