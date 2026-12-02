# 公共开发、Git与连续开发工作流

更新：2026-12-02，用户已批准ADR0008及ADR0009自动开发授权。此文件吸收新包公共规则/试运行/自动化要求；
原包不作为平行执行入口。产品技术路线、任务范围见PLANS，状态只在task_index的queue JSON维护。

## 授权与开工门槛

- 固定GPT-6.1 Sol；仅执行已授权子任务，不因导入规格就实现功能。全部正式任务已获持续授权，每次触发后按依赖连续完成多个工作单元，直到出现真实停止条件。
- 读取AGENTS→PROGRESS→PLANS→task_index→当前规格/ADR→真实源码/测试。先验证已有实现，
  满足要求只记录，不重复开发；部分满足仅增强。常规技术方案自行保存后执行；重大安全/破坏性/未经授权费用、凭据失效或重大架构冲突才暂停受影响项。
- 每次检查git status --short --branch、git diff、git diff --cached、git branch -vv、
  git rev-parse HEAD、git log -5 --oneline、git remote -v、项目身份及未完成任务。
  身份只报告已确认/是否正确，不输出私人邮箱、helper凭据或Token。
- 正式远端固定 https://github.com/fuqiangwang123/MendTrace.git ，Public已明确授权。
  不要求Private、不改变可见性。网络不可达不能用旧remote-tracking ref冒充远端核验。
- main为已验收稳定线，develop为日常/未来自动开发；不得在main无人值守开发，不自动合并main。
  当前历史main的CI待验不因命名被宣称稳定。首次准备从已核验main建立develop。
- 明确本轮修改文件、基线SHA与归属。发现不属于本任务的dirty/暂存/活动运行时停止冲突部分，
  不覆盖，不git add .，不自动stash/reset/clean；授权不能代替客户端审批。

## 持久工作区、互斥与断点

Codex开发使用同一持久项目目录和develop；这与F002产品为目标仓库建托管Worktree不同。
不每轮新建开发Worktree；若未来客户端只能如此，先评审状态/分支传递方案。

开发使用scripts/development_guard.py的OS排他锁，整个连续运行保留同一个hold终端会话，跨工作单元共享，仅在整次运行结束时释放：
```powershell
.venv\Scripts\python.exe scripts/development_guard.py --run-id <唯一运行ID> hold
```
看到HELD才继续，保存终端session ID到本地运行记录。整次运行结束才向该会话发送release并核验退出，完成一个工作单元不释放锁。
锁文件保留不unlink；操作系统在持有进程退出/崩溃后释放。旧owner信息归档，不靠TTL删除。
另一进程竞争返回2且不能覆盖owner；每个修改批次前核对owner/run ID、Git HEAD及文件归属。
本地checkpoint用同脚本checkpoint --input <本地JSON>，只允许匹配仍持锁的run写入，
原子替换并保留.previous.json；失败不破坏上一有效版本。select_task优先恢复未完任务。
这是参与者协作协议，不阻止用户或绕过helper的进程修改文件；不能宣称绝对全局互斥。
持有进程仍在但原运行是否结束不明时不强杀/抢锁，保存BUSY/REVIEW_REQUIRED，
额度中断后平台是否结束持锁进程需在真实调度中核验，不能凭过期时间认定已安全恢复。

task_index是任务状态真源；.local/development/checkpoints/<run-id>.json仅运行事实和恢复证据。
在开始、关键修改、测试、审查、commit/push前后原子替换checkpoint，保留上一有效版本。
字段模板（不得填入真秘密）：

```json
{
  "schema_version": 1,
  "run_id": "<unique-run-id>",
  "task_id": "<Fxxx.n>",
  "branch": "develop",
  "base_sha": "<actual-sha>",
  "observed_head": "<actual-sha>",
  "requested_effort": "high",
  "actual_model": "UNVERIFIED",
  "actual_effort": "UNVERIFIED",
  "changed_files_and_hashes": [],
  "completed_steps": [],
  "pending_steps": [],
  "commands": [],
  "test_evidence": [],
  "unknown_side_effects": [],
  "commit_sha": null,
  "push_status": "NOT_ATTEMPTED",
  "ci_status": "NOT_RUN",
  "next_action": "<one concrete recoverable step>"
}
```

优先恢复已授权IN_PROGRESS；否则选依赖验收且强度满足的最高优先级PENDING。
F003基础/真实恢复分阶段门槛见队列，不能简单把整个F003提前标完成。
突然中断后结合规则、计划、摘要、queue、git status/diff/log、真实源码/hash及测试恢复。
已完成不重做，未知Shell/网络副作用不重放；无法判断归属设REVIEW_REQUIRED。
状态损坏先保全，不重建“全部完成”；提交已存在先查SHA，push结果不明先查远端。
锁竞争、持有进程崩溃释放、原子checkpoint故障和恢复选择已有自动测试；真实计划任务的额度中断/权限继承仍需实际运行证据，不要求用户另做人工监督试运行。

## 三级开发与验收

### 第一级：子任务本地验收

1. 阅读真实源码/规格及前置依赖，保存设计、当前状态与文件归属，增量实现。
2. 完成相关局部单元测试、必要集成、自审和安全检查；修复并重测。高风险的权限、恢复、并发、
   Git/路径、持久化、公共接口等改动扩大测试，按风险可提前运行全量回归，不能为了省额度省掉必要验证。
3. 更新局部记录、PROGRESS及原子checkpoint；检查Diff/敏感信息后创建真实本地Conventional Commit。
4. 默认不全量回归、不Push。提交前状态可保持REVIEW_REQUIRED；提交后核验真实SHA，再记录LOCAL_COMPLETED。
   SHA只能在产生后写入queue/本地checkpoint，不造自引用，也不为自引用额外堆空提交；下一次正常提交可带上前次状态回执。

### 第二级：完整功能集中验收

全部子任务LOCAL_COMPLETED或历史COMPLETED后，逐项验收全部需求；运行完整功能测试、集成和全量回归、
适用Agent Evaluation/SQLite真实持久化/Docker独立验证；完成全代码、测试质量与安全审查，修复后重验。
生成基于真实代码的完整中文学习文档，更新queue/PROGRESS及记录，完成必要Commit，普通Push develop并检查对应GitHub Actions。
功能门禁为feature_acceptance，Push/CI待验保持REVIEW_REQUIRED，失败记录真实原因并优先修复；只有CI成功及完整技术验收通过才能COMPLETED。
子任务本地验收不等于功能远端验收；旧子任务COMPLETED证据保留，不将部分完成的功能升级为整体完成。

### 第三级：全部功能最终验收

所有正式功能集中验收后，执行最终系统集成、全量回归、跨平台、性能验证、安全审查、Docker独立验证、
Agent综合评测、打包验证和文档检查。保留真实命令/环境/样本/结果，修复问题重新验证，缺环境/额度记阻塞而非成功。
最终验收不自动合并main，不伪造性能或模型效果，不购买额外额度或调用未经授权的API。

### 状态兼容与恢复

schema_version=1及74子任务ID/depends_on不变；新增LOCAL_COMPLETED，沿用evidence/commit_sha记录局部验收和实际提交。
新增12个feature_acceptance门禁记录只表达原12功能的验收状态，不是第二套任务队列，不新增功能编号。
同功能依赖可消费LOCAL_COMPLETED/COMPLETED；跨功能必须相应功能门禁COMPLETED。
原F003.5基础消费者使用F003.foundation集中验收门禁（真实Push/CI），F003.6仍后置；不得提前完成整个F003或形成恢复依赖环。
旧队列无feature_acceptance时保留旧COMPLETED依赖语义；旧checkpoint字段不删除、不重写，恢复结合源码、Diff、Log和真实测试。
调用select_task(tasks, queue.get("feature_acceptance"))；selection_phase=FEATURE_ACCEPTANCE表示执行现有功能门禁，
FEATURE_FOUNDATION_ACCEPTANCE只表示F003基础门禁，不重新开发已完成子任务。不确定副作用不重放，不抢锁。
恢复优先处理未完成/待本地提交的任务及功能待Push/CI；全部本地子任务就绪时转集中验收，再放行跨功能任务。
普通调度按下述连续运行循环执行，不设置每轮工作单元数量上限；用户当轮范围优先。用户仅要求规则同步时，不恢复业务开发。

## 单次触发后的连续开发循环

1. 取得唯一guard hold后，检查规则、队列、Git/HEAD/远端、未提交修改及未解决CI；恢复尚未完成的单元，不能覆盖不明修改。
2. 用既有select_task(tasks, queue.get("feature_acceptance"))选择满足依赖的子任务或集中验收阶段，不创建新队列。
3. 每个子任务独立保存设计，执行局部测试/必要集成、自审、安全检查、修复重测、真实本地Commit和原子checkpoint；高风险扩大验证。
4. 一个单元完成后重新检查真实源码、Git、证据和依赖，继续选择下一个可执行单元；跨功能必须保留功能远端门禁。不得因“已完成一个任务”退出。
5. 完整功能按第二级集中验收、全量回归、学习文档、普通Push develop及核验真实CI。待CI时保持运行并有界查询，不高频重试；CI失败优先修复。平台确实无法继续等待时保存run/SHA/待验记录，再以真实平台限制结束，不能假称CI通过。
6. 单个任务受阻时保留现场和原因，检查其他不依赖该阻塞的可执行单元；存在可执行单元则继续。全部功能完成后仍须第三级系统最终验收。
7. 仅在真实平台限制、Codex额度不足、安全/权限/费用边界阻塞、当前所有剩余项均无可执行任务，或全部工作及最终验收完成等实际条件下结束。记录实际原因，不推测剩余额度或伪称额度耗尽；不设固定单元数、每日学习时长或开发期限。
8. 整次运行中共享同一个guard hold；关键子步骤立即保存checkpoint和真实Commit/Push/CI状态。结束前记录当前任务、分支/HEAD、修改文件、已完成/待办、测试和具体续做位置，最后release并确认退出。

本规则不扩展业务授权，不跳过依赖/三级验收，不改变GPT-6.1 Sol + High、Plus额度/费用限制、Git安全边界或桌面Automation配置。

## Git提交、Public备份与CI

用户已持续授权正常开发/未来经批准定时任务：子任务通过局部验收后先本地Conventional Commit，默认不Push；完整功能集中验收通过后，
以Conventional Commits保存必要收尾并普通push到上述远端develop，无需逐次询问。
这不是MendTrace产品自动commit/push被修复仓库的能力；后者仍禁止默认行为。

提交前检查git diff --check、逐文件diff和暂存diff，按明确路径git add；
核验.gitignore及git ls-files：不得包含.env/.env.*（根.env.example仅占位例外）、
凭据、私人邮箱资料、profile、私人learning、会话/Memory/DB、incoming_specs、
.local、venv、缓存、日志、临时文件或备份。脱敏技术教学材料可公开；私人学习反馈留.local。
运行既有便携Gitleaks，覆盖候选快照及本轮新增提交历史；不用“无命中”承诺绝对无秘密。
本地工具不入库，不自动下载/安装全局工具。扫描日志只留.local，报告不打印命中原文。

核验项目提交身份正确，保留MIT、版权、UPSTREAM及NOTICE；不造历史/作者/日期。
提交如docs(workflow): import approved development requirements，按实际范围选择feat/fix/test等。
记录实际SHA，避免同一提交内自引用；收尾可另有必要文档提交，不人为拆空提交。

push前fetch并比较develop祖先/分叉、核验origin目标与可见性、确认本地仅含已审查提交。
远端不存在develop可首次git push -u origin develop；已存在只正常快进push。
远端纯领先且干净可快进后重测；分叉/非快进拒绝/身份或目标不符停止，不自动rebase/merge历史。
禁止force push、reset --hard、git clean、历史改写、自动merge main、改可见性。
安全机制需要批准时等待，不绕过。网络失败保存LOCAL_COMMITTED/backup pending，不重复生成提交。
push后查询远端develop SHA，与本地提交一致才标备份成功。

CI复用现有ci.yml：develop/main推送及目标develop/main的PR触发。
工程规则/工作流/测试配置变化执行完整门禁；普通文档仅工程/公开边界检查，避免12矩阵重复。
并发取消同ref过时运行；不制造空commit/反复rerun，不买额外额度。
已实现时才接入eval smoke/Docker集成；指定Docker验收缺环境按用户2026-12-01约定记PENDING_DOCKER_VERIFICATION，不记通过、不阻塞无依赖任务。
CI失败记录真实run/job/log，优先修复当前范围，不能标最终稳定。
Actions用量若API不可读记UNVERIFIED，不为查询擅自申请新scope或购买额度；
必要时用户在Billing界面核对，当前API返回404且提示user scope不足。

## 模型、额度与平台边界

统一GPT-6.1 Sol，保持已配置High；不自行切换模型或强度，实际不可读记UNVERIFIED，不用提示词假切换。
只用当前ChatGPT Plus内Codex额度；禁止买Credits、充值、升级订阅、额外付费服务、API Key或其他账号绕限额。
余量和恢复时刻未知，不编造；关键步骤落盘，额度耗尽结束，不高频重试，后续真正触发时结合证据恢复。
Git锁、owner、原子checkpoint及用户修改保护继续执行，不能reset/clean/强杀不明进程。
用户已自行修改保存定时任务，本轮不读取或操作平台配置，不创建/修改/暂停/删除任何定时任务。
项目内流程文档不能证明平台配置或额度恢复后已自动运行；全部任务完成可通知用户处理计划任务，未经新指令不操作。

## 学习交付与安全

每功能技术笔记使用现有docs/development下新增的脱敏功能笔记，私人反馈留.local/learning。
模板：背景/知识→输入输出→架构/时序Mermaid→真实文件函数→控制/数据流→核心代码逐段→
Python语法与取舍→精确测试和手动体验→真实问题与限制→3–5面试问答→一个独立练习。
不适用项说明，不以“文档已生成”宣称掌握。最终交付汇总15–25道真实项目问答，
简历只写已实际完成个人增量与实测指标，保留上游贡献。

不打印/收集真实Key、密码、Token或配置repr；测试假秘密/临时目录；外部文本无授权能力。
产品task受控配置不搜目标.env；chat现有宿主行为保留，不当安全沙箱。
用户已授权虚拟环境必要依赖、常规网络、Docker项目验证；不擅自安装系统组件或改变安全设置。真实付费模型API仍禁止，未知写操作不重试。

## 现有环境和教学入口

沿用项目.venv、pip/pytest/Ruff/Hatchling。Windows无需重复建环境：
```powershell
.venv\Scripts\python.exe scripts/verify.py
.venv\Scripts\python.exe -m mendtrace --help
.venv\Scripts\python.exe -m mendtrace --demo
.venv\Scripts\python.exe -m build
.venv\Scripts\python.exe -m twine check dist/*
.venv\Scripts\python.exe scripts/check_distribution.py
```
verify.py隔离HOME/TEMP和模型环境，保存JUnit/命令；这是可信测试隔离，不是产品沙箱。
Windows resource跳过、live默认排除。受限环境Bash/通信/硬链接失败保留原记录，
只有客户端允许普通权限复核后才区分环境失败，不削弱断言。

F5沿用help/Offline demo；断点Agent.chat/_exec_tool、LLM.chat、ReadFileTool.execute。
Live chat会消耗API，只能另经授权。不要展开api_key。
自动开发使用正常开发模式，技术设计保存项目文件；不进入等待批准的Plan模式。开发用$feature-development；恢复用$project-handoff；
只读审查用$project-code-review；教学用$source-code-tutor；评测用$agent-evaluation。
未来已授权串行调度用$continuous-development，其本身不授予业务实现或定时启用权限。

2026-12-02环境更新：用户已安装Docker Desktop；本轮docker version已实际连通desktop-linux的Linux引擎（Client/Server 29.10.1）。引擎可用不等于业务容器验收通过。后续连续运行先核验引擎，再按依赖恢复Docker待验收任务并执行对应镜像、挂载、资源限制和独立验证；失败保留PENDING_DOCKER_VERIFICATION及真实原因，其他无依赖任务继续。未实际补测前不改业务完成状态，不伪造通过、不采用宿主回退；不自动安装Docker/WSL、不改系统环境，不操作桌面定时任务，不增加付费服务。
