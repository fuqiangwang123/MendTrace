# 公共开发、Git与连续开发工作流

更新：2026-12-01，用户已批准ADR0008及ADR0009自动开发授权。此文件吸收新包公共规则/试运行/自动化要求；
原包不作为平行执行入口。产品技术路线、任务范围见PLANS，状态只在task_index的queue JSON维护。

## 授权与开工门槛

- 固定GPT-6.1 Sol；仅执行已授权子任务，不因导入规格就实现功能。全部正式任务已获持续授权，按依赖执行，一轮一个子任务。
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

开发使用scripts/development_guard.py的OS排他锁，整个写入轮次保留hold终端会话：
```powershell
.venv\Scripts\python.exe scripts/development_guard.py --run-id <唯一运行ID> hold
```
看到HELD才继续，保存终端session ID到本地运行记录。结束向该会话发送release并核验退出。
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

## 单个子任务的开发与验收

1. 明确ID、授权、直接依赖、验收及原回归基线，记录IN_PROGRESS与下一步。
2. 说明背景、输入输出、调用/数据流、状态/错误、兼容性、最小设计及替代取舍。
   确定性新行为适用TDD；文档/机械修改不强造镜像测试；只改本任务范围。
3. 使用临时可信夹具运行单元、集成、负向及适用全量回归；不删除断言/跳过失败来变绿。
   命令、cwd、环境、退出码、数量、跳过原因、SHA和日志均真实记录。
4. 审查正确性、权限/路径、取消/超时、幂等、秘密、资源、类型/兼容及无关复杂度。
   审查可由当前执行者完成并注明范围；常规代码审查和测试质量审查由Codex专门轮次执行并记录；重大安全或架构冲突才保留REVIEW_REQUIRED。
5. 更新对应规格、CHANGELOG、技术/学习文档及queue；PROGRESS只同步摘要。
   未来产品命令/测试文件在实际存在前不可写成已运行。
6. 测试/安全/审查满足后按以下Git规则提交备份，分别记录实现、提交、push和CI。
   CI未完/未通过技术验收的任务不能放行下游。一个子任务收尾后停止，不自动扩大到下一功能。

## Git提交、Public备份与CI

用户已持续授权正常开发/未来经批准定时任务：每个可验收子任务通过本地测试、安全与审查后，
以Conventional Commits真实commit并普通push到上述远端develop，无需逐次询问。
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
已实现时才接入eval smoke/Docker集成；指定Docker验收缺环境失败/阻塞，不skip当通过。
CI失败记录真实run/job/log，优先修复当前范围，不能标最终稳定。
Actions用量若API不可读记UNVERIFIED，不为查询擅自申请新scope或购买额度；
必要时用户在Billing界面核对，当前API返回404且提示user scope不足。

## 模型与真实推理强度

仅GPT-6.1 Sol，requested_effort与实际配置分开：
Low=机械状态/录入/简单文档；Medium=局部实现/单测/常规修复；
High=契约、恢复、权限、Docker、MCP、预算、Verifier和复杂审查；
Extra High=xhigh用于特别复杂设计/顽固故障；只有真实受支持配置才切换，不因普通实现细节询问用户。
没有授权不用max/ultra或多Agent，不因额度低换模型/降低测试要求。

2026-11-30本地CLI0.162.1，配置gpt-6.1-sol/high，模型缓存列low/medium/high/xhigh；
这不证明当前聊天实际模型，也不证明定时任务按子任务动态切换。
官方支持任务配置模型/强度和本地/Worktree；App Server支持turn/start的model/effort。
当前会话无automation_update，未验证桌面动态调度入口，actual不可读记UNVERIFIED。
[计划任务文档](https://learn.chatgpt.com/docs/automations?surface=app)，
[App Server文档](https://learn.chatgpt.com/docs/app-server)。

不通过修改全局config来假装改变当前轮次；启动时由受支持入口核验模型/强度。
任务级动态切换尚未验证，按用户指定统一GPT-6.1 Sol + High；Low/Medium/High/Extra High仍记录为建议等级，actual不可读记UNVERIFIED，不虚构切换。
不因强度调度反复要求人工确认，不额外启动付费API或模型；GPT-6.1 Sol不可选才报告阻塞。

## 额度与实际自动化配置

2026-12-01原生Scheduled界面已保存并启用唯一“MendTrace持续开发”，每6小时，本地运行、Sol/High；
真实调度首轮权限/目录验证与额度后续做尚待实际运行，不等于创建聊天的保存确认。见automation_startup.md。
用户已明确授权唯一写入型任务，每6小时尝试一次，固定项目/develop，每轮一个有界子任务。
不要求额外人工监督试运行；用自动测试和实际首轮验证锁/恢复/权限/提交备份。定时任务是否已创建以服务返回ID或客户端实际保存状态为准。
定时频率不是开发周期；不设每日学习时长、工期或截止日期。
届时先用真实automation_update入口查现有任务并复用；无工具或设置入口说明限制，
不得写内部数据库/伪造平台配置。通过支持的Run now执行首轮并核验；当前交互运行不能冒充计划任务首轮。

5小时/周余量与重置时刻未知，不编造额度数字，不购买、不自动充值/续购、不升级套餐、不换账号规避，不用API Key调用模型或绕过Plus额度。
每关键步骤落盘，不依赖结束回调；额度中断下轮按实际Git/代码/测试接续。
无可执行项、未解除阻塞、审批/模型强度/环境不足时结束，不能反复做无效开发。
全部批准任务完成后通过受支持入口停用；若不能操作，报告用户手动关闭，不声称已暂停。
本地任务需电脑/客户端/目录可用；平台暂停后的恢复行为尚UNVERIFIED。
MendTrace产品预算与Codex平台额度是两个概念，F006不能控制订阅额度。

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
