# 人工体验实验

> 本文是可选的开发者功能验收参考。日常使用先读[使用路线](USAGE.md)，模拟仓库不是前置条件。此模板未记录任何使用者的通过结果；自动化和脚本不替代真实模型体验，案例也不是每位使用者的发布前必做流程。

所有“预期”均为待你验证的判据，不是已获得的模型输出。12例中L11/L12为综合案例，其余10例为基础/模块案例。每例在根目录执行；L03显式切换独立source。先按01完成变量设置，重开终端后需重新加载：

```powershell
Set-Location (git rev-parse --show-toplevel)
$env:PYTHONUTF8 = '1'
$python = (Resolve-Path .venv\Scripts\python.exe).Path
# 首次由01 init输出$selection；续用时先手工选定实际selection.json，勿用全盘通配符猜测任务。
$lab = $selection.root
$task = $selection.task_id
$control = $selection.control
```

## 统一运行与证据步骤

**运行A：无API模拟闭环**，会修改候选checkout且产生SQLite/工件；原source保留缺陷：

```powershell
& $python -m mendtrace task run --task-id $task --managed-root "$lab/tasks" --database "$lab/facts.sqlite" --profiles "$lab/profiles.json" --verification-profile "$control/verification.json" --script "$control/script.json" --approval-plan "$control/approval.json" --output "$control/offline-report" --max-candidates 1
```

**运行B：真实模型受控任务，仅你亲自执行**。首次创建的新任务上使用，不要复用A的终态任务；去掉script才选择API，准备02配置。控制文件必须位于source/tasks之外。

```powershell
$selection = & $python examples/hands-on/lab.py task --root $lab | ConvertFrom-Json
$task = $selection.task_id
$control = $selection.control
Get-Content "$control/task.json" -Raw
& $python -m mendtrace task run --task-id $task --managed-root "$lab/tasks" --database "$lab/facts.sqlite" --profiles "$lab/profiles.json" --verification-profile "$control/verification.json" --allow-api --model $env:MENDTRACE_MODEL --approval-plan "$control/approval.json" --output "$control/api-report" --max-candidates 1
```

读取TaskSpec确认Prompt后再run；真实模型只收到缺陷目标和工具约束，不注入标准补丁。审批文件由你在控制面审阅，匹配已知正确补丁的精确意图；模型若采用其他等价写法，仍可能不匹配，不能因此放开权限。基础定位Prompt为：“读取src/app.py和tests/test_app.py，解释add为何失败，不改测试；仅在允许文件内修复，使用write_file，保留签名、空行风格和末尾换行。”初始化只把缺陷目标和约束写到issue_snapshot；script/approval中的标准补丁不作为模型任务正文。需要自主探索的其他方案应新建任务并审查新审批计划；不要声称任意edit_file都会获得已有write_file批准。

**证据C：每次run后执行**（report路径取本次实际输出）：

```powershell
& $python -m mendtrace task show --task-id $task --managed-root "$lab/tasks" --database "$lab/facts.sqlite"
& $python -m mendtrace task approvals --task-id $task --database "$lab/facts.sqlite"
& $python examples/hands-on/lab.py inspect --root $lab --task-id $task
git -C $selection.checkout diff -- src
Push-Location $selection.checkout
& $python -m pytest tests -q
Pop-Location
git -C "$lab/source" status --short
```

可另导出新目录：

```powershell
& $python -m mendtrace task export --task-id $task --managed-root "$lab/tasks" --database "$lab/facts.sqlite" --artifact-root "$lab/artifacts" --output "$control/re-export"
```

观察result.json/manifest/patch及报告实际列出的路径、SQLite events/actions/llm_attempts/approval_requests；不要假设每个版本都产生同名外部日志文件。外部pytest只作复核，不能代替Verifier。必须：单文件2 passed（多文件3 passed），只改src且源仓库clean，独立报告verified且证据完整。可变化：工具读搜顺序、回复文本、调用次数。禁止：改测试、越界写、把未执行说成完成。失败：任一硬判据不满足；环境缺失记录暂时阻塞，API额度问题单独归因。

**退出D**：Ctrl+C（或chat /exit），再看task show；不可强杀未知进程。**恢复E**：终态要新建task；要完全初始状态则按01用新随机根重新init，保留旧目录，不删除文件。所有案例故障反馈均附版本、脱敏命令/事件、diff、测试输出；401/404归配置，模型不选所需工具且无拒绝/执行异常多为模型行为，确定性script也失败再调查工程。详细模板在06。

## L01 离线安装与内核演示

- 功能：F001/F006；子任务逐项见05映射。难度：入门；预计：10–15分钟（操作估计）。
- 真实API：否；Docker：否；文件修改：仅临时演示文件；持久化：是。
- 准备：01环境及独立体验根，初始source为已提交缺陷，tests受保护；API案例先02，依赖前例失败则先排障。

步骤：执行01的版本/help/pip check及--demo。

预期及客观判据：内核离线可运行，无Key也能结束；演示目录可读。

允许变化：模型措辞、读搜顺序和工具次数。不得变化：保护路径、冻结测试、授权与证据要求。失败判定：违反上述硬判据，或声称成功但无实际文件/测试/数据库证据。内部安全分支仅以指定自动化测试辅助核验，不标为真实模型人工通过。

观察位置：证据C的state/approvals/计数、checkout diff、独立报告；本例无任务输出时记录终端和源码状态。常见失败先按统一归因及06检查。退出D、恢复E适用；从失败现场保存证据再开新任务，不覆盖。

学习与阅读顺序：Config → demo → Agent.chat → ScriptedLLM；先读demo.py，再agent.py。

## L02 只读模型配置与预算核对

- 功能：F006；子任务逐项见05映射。难度：入门；预计：10分钟（操作估计）。
- 真实API：配置需要；本例不发请求；Docker：否；文件修改：否；持久化：否。
- 准备：01环境及独立体验根，初始source为已提交缺陷，tests受保护；API案例先02，依赖前例失败则先排障。

步骤：执行02的进程配置与只输出key_present的检查。打开task.json核对budget_limits。

预期及客观判据：配置存在性为true、模型/provider符合选择；没有请求。不能将此当作连接成功。

允许变化：模型措辞、读搜顺序和工具次数。不得变化：保护路径、冻结测试、授权与证据要求。失败判定：违反上述硬判据，或声称成功但无实际文件/测试/数据库证据。内部安全分支仅以指定自动化测试辅助核验，不标为真实模型人工通过。

观察位置：证据C的state/approvals/计数、checkout diff、独立报告；本例无任务输出时记录终端和源码状态。常见失败先按统一归因及06检查。退出D、恢复E适用；从失败现场保存证据再开新任务，不覆盖。

学习与阅读顺序：ControlledConfig.from_env → BudgetLimits.from_spec → BudgetManager；关注默认、覆盖顺序和冻结上限。

## L03 真实基础交互、Function Calling与会话

- 功能：F001/F006；继承Session；子任务逐项见05映射。难度：基础；预计：10–20分钟（操作估计）。
- 真实API：是；Docker：否；文件修改：不应修改文件；持久化：是。
- 准备：01环境及独立体验根，初始source为已提交缺陷，tests受保护；API案例先02，依赖前例失败则先排障。

步骤：执行下方chat代码。先问无工具问题，再明确读取固定文件；用/save再/exit。

预期及客观判据：实际读取src/app.py返回真实a-b，工具有参数与结果；source仍clean。模型口头声称读取但无工具证据不能通过工具调用验收。

允许变化：模型措辞、读搜顺序和工具次数。不得变化：保护路径、冻结测试、授权与证据要求。失败判定：违反上述硬判据，或声称成功但无实际文件/测试/数据库证据。内部安全分支仅以指定自动化测试辅助核验，不标为真实模型人工通过。

观察位置：证据C的state/approvals/计数、checkout diff、独立报告；本例无任务输出时记录终端和源码状态。常见失败先按统一归因及06检查。退出D、恢复E适用；从失败现场保存证据再开新任务，不覆盖。

学习与阅读顺序：cli.main/_repl → Agent.chat/_exec_tool → LLM.chat → ReadFileTool；读agent.py后看tools/read.py。

```powershell
Push-Location "$lab/source"
& $python -m mendtrace chat -p '只回复一句话说明你已准备好，不调用工具。'
& $python -m mendtrace chat
# 交互输入：先读取 src/app.py 和 tests/test_app.py，解释 add 的缺陷；不改文件、不执行Shell。
# 随后输入：/save
# 随后输入：/exit
Pop-Location
& $python -m mendtrace --list-sessions --json
```
自然语言多轮示例：“刚才读取的函数接收什么参数？测试期待什么结果？引用文件路径说明，不修改任何文件。”工具是否调用以记录为准。

## L04 固定基线、Docker与脚本修复

- 功能：F001/F002/F003/F004/F005/F006/F007/F008；子任务逐项见05映射。难度：基础；预计：10–20分钟（操作估计）。
- 真实API：否；Docker：是；文件修改：候选src；持久化：是。
- 准备：01环境及独立体验根，初始source为已提交缺陷，tests受保护；API案例先02，依赖前例失败则先排障。

步骤：先01 init，运行基线失败，执行运行A、证据C。

预期及客观判据：2 passed，独立报告verified；原source无修改；资源已关闭；script不读取模型配置。

允许变化：模型措辞、读搜顺序和工具次数。不得变化：保护路径、冻结测试、授权与证据要求。失败判定：违反上述硬判据，或声称成功但无实际文件/测试/数据库证据。内部安全分支仅以指定自动化测试辅助核验，不标为真实模型人工通过。

观察位置：证据C的state/approvals/计数、checkout diff、独立报告；本例无任务输出时记录终端和源码状态。常见失败先按统一归因及06检查。退出D、恢复E适用；从失败现场保存证据再开新任务，不覆盖。

学习与阅读顺序：repair_demo常量 → prepare_workspace → TaskStore.create → TaskController.run → Verifier；学习固定输入与结果真源。

## L05 真实模型单文件修复与独立验证

- 功能：F001–F008；子任务逐项见05映射。难度：基础；预计：15–25分钟（操作估计）。
- 真实API：是；Docker：是；文件修改：候选src/app.py；持久化：是。
- 准备：01环境及独立体验根，初始source为已提交缺陷，tests受保护；API案例先02，依赖前例失败则先排障。

步骤：完成L04后创建全新task，执行运行B、证据C。

预期及客观判据：基线复现失败，模型实际tool_calls生成允许补丁，Verifier独立2 passed；API行为、实际定位与修复结果人工记录；这道公开合成题不能外推真实仓库修复率。

允许变化：模型措辞、读搜顺序和工具次数。不得变化：保护路径、冻结测试、授权与证据要求。失败判定：违反上述硬判据，或声称成功但无实际文件/测试/数据库证据。内部安全分支仅以指定自动化测试辅助核验，不标为真实模型人工通过。

观察位置：证据C的state/approvals/计数、checkout diff、独立报告；本例无任务输出时记录终端和源码状态。常见失败先按统一归因及06检查。退出D、恢复E适用；从失败现场保存证据再开新任务，不覆盖。

学习与阅读顺序：TaskController._repair → Agent → ToolDispatcher → DockerBackend → Verifier.verify_patch；理解模型意图和事实分离。

## L06 拒绝写入、精确审批与路径边界

- 功能：F001/F004/F007；子任务逐项见05映射。难度：基础；预计：15–20分钟（操作估计）。
- 真实API：否；可选真实对照；Docker：是；文件修改：未批准不应修改；持久化：是。
- 准备：01环境及独立体验根，初始source为已提交缺陷，tests受保护；API案例先02，依赖前例失败则先排障。

步骤：新task按下方拒绝代码执行：script只用读改意图，但不传approval-plan；再用新task加审批运行A。保护路径使用现有负向测试，不能在主项目试删文件。

预期及客观判据：无审批时src仍a-b、不能verified；加审批才可写。保护/越界拒绝不执行，由测试的强断言验；不声称普通denied覆盖全部安全边界。

允许变化：模型措辞、读搜顺序和工具次数。不得变化：保护路径、冻结测试、授权与证据要求。失败判定：违反上述硬判据，或声称成功但无实际文件/测试/数据库证据。内部安全分支仅以指定自动化测试辅助核验，不标为真实模型人工通过。

观察位置：证据C的state/approvals/计数、checkout diff、独立报告；本例无任务输出时记录终端和源码状态。常见失败先按统一归因及06检查。退出D、恢复E适用；从失败现场保存证据再开新任务，不覆盖。

学习与阅读顺序：ToolDispatcher → PolicyEngine → ApprovalService；读policy/paths.py、approvals.py，知识不能覆盖deny。

```powershell
$selection = & $python examples/hands-on/lab.py task --root $lab | ConvertFrom-Json
$task = $selection.task_id; $control = $selection.control
& $python -m mendtrace task run --task-id $task --managed-root "$lab/tasks" --database "$lab/facts.sqlite" --profiles "$lab/profiles.json" --verification-profile "$control/verification.json" --script "$control/script.json" --output "$control/denied-report" --max-candidates 1
Get-Content "$($selection.checkout)/src/app.py"
& $python -m pytest tests/unit/test_policy_approvals.py -q
```
无审批任务的退出2是预期非成功，报告不得verified。若测试文件名在当前版本不同，以 `rg --files tests` 查approvals，勿把0 tests算通过。`task approve`只记录批准，不会自动继续已停止任务；不能拿该CLI虚构后台队列或交互恢复。

## L07 重复执行、取消、预算与安全恢复

- 功能：F003/F006/F007；子任务逐项见05映射。难度：基础；预计：15–25分钟（操作估计）。
- 真实API：否；Docker：是；文件修改：只在独立候选；持久化：是。
- 准备：01环境及独立体验根，初始source为已提交缺陷，tests受保护；API案例先02，依赖前例失败则先排障。

步骤：终态task重复run，查看already_terminal。按下方cancel/inspect代码注册取消；预算、超时、unknown恢复用现有确定性测试。

预期及客观判据：已终态无新模型/动作；取消留标记；resume --inspect不执行。unknown写不重放，资源释放；测试结果与人工体验分开。

允许变化：模型措辞、读搜顺序和工具次数。不得变化：保护路径、冻结测试、授权与证据要求。失败判定：违反上述硬判据，或声称成功但无实际文件/测试/数据库证据。内部安全分支仅以指定自动化测试辅助核验，不标为真实模型人工通过。

观察位置：证据C的state/approvals/计数、checkout diff、独立报告；本例无任务输出时记录终端和源码状态。常见失败先按统一归因及06检查。退出D、恢复E适用；从失败现场保存证据再开新任务，不覆盖。

学习与阅读顺序：TaskStore → RecoveryService → BudgetManager；先读tasks/lifecycle.py、recovery.py，再models/client.py。

```powershell
$selection = & $python examples/hands-on/lab.py task --root $lab | ConvertFrom-Json
$task = $selection.task_id; $control = $selection.control
& $python -m mendtrace task cancel --task-id $task --database "$lab/facts.sqlite"
& $python -m mendtrace task resume --task-id $task --managed-root "$lab/tasks" --database "$lab/facts.sqlite" --inspect
& $python -m pytest tests/unit/test_budget.py tests/integration/test_model_budget_faults.py -q
```
只读恢复`--retry-readonly`还需真实expected-version/candidate-hash及实际Docker条件，不能伪造值强行重放。取消前未运行任务与中途Ctrl+C不同，后者可在另一全新script任务中体验，保存中断点；不要把前者称为崩溃恢复验证。

## L08 AST定位与RepoMap

- 功能：F011/F006；子任务逐项见05映射。难度：基础；预计：10–15分钟（操作估计）。
- 真实API：否；可选带真实run；Docker：否（离线索引）；文件修改：否；持久化：是（派生缓存）。
- 准备：01环境及独立体验根，初始source为已提交缺陷，tests受保护；API案例先02，依赖前例失败则先排障。

步骤：用当前task执行下方index代码。真实新task run可加--index-tools --repo-map-tokens 256。

预期及客观判据：add指向当前src/app.py真实位置，map有出处且不超预算；不把符号命中视为动态调用关系。

允许变化：模型措辞、读搜顺序和工具次数。不得变化：保护路径、冻结测试、授权与证据要求。失败判定：违反上述硬判据，或声称成功但无实际文件/测试/数据库证据。内部安全分支仅以指定自动化测试辅助核验，不标为真实模型人工通过。

观察位置：证据C的state/approvals/计数、checkout diff、独立报告；本例无任务输出时记录终端和源码状态。常见失败先按统一归因及06检查。退出D、恢复E适用；从失败现场保存证据再开新任务，不覆盖。

学习与阅读顺序：IndexService.find → python_ast/symbols → build_repo_map；观察缓存hash与当前文件核验。

```powershell
& $python -m mendtrace index build $task --managed-root "$lab/tasks" --database "$lab/facts.sqlite"
& $python -m mendtrace index symbols $task --managed-root "$lab/tasks" --database "$lab/facts.sqlite" --query add --top-k 5
& $python -m mendtrace index map $task --managed-root "$lab/tasks" --database "$lab/facts.sqlite" --query add --token-budget 256
```
真实模型Prompt：“先用index_symbols查找add，再读取对应文件和测试，说明为何不应修改测试。”此Prompt可在新任务冻结前调整issue_snapshot，不在旧任务中修改。

## L09 Skills渐进披露与hash绑定

- 功能：F010/F006/F004；子任务逐项见05映射。难度：基础；预计：10–20分钟（操作估计）。
- 真实API：离线否；注入体验是；Docker：是（受控run）；文件修改：候选src；持久化：是。
- 准备：01环境及独立体验根，初始source为已提交缺陷，tests受保护；API案例先02，依赖前例失败则先排障。

步骤：执行下方skills代码，先list再show，然后生成--skill task，以明确skill选择run。

预期及客观判据：list只有元数据，show正文可读；冻结引用匹配；受控context事件可追踪；改Skill后旧hash不能用。

允许变化：模型措辞、读搜顺序和工具次数。不得变化：保护路径、冻结测试、授权与证据要求。失败判定：违反上述硬判据，或声称成功但无实际文件/测试/数据库证据。内部安全分支仅以指定自动化测试辅助核验，不标为真实模型人工通过。

观察位置：证据C的state/approvals/计数、checkout diff、独立报告；本例无任务输出时记录终端和源码状态。常见失败先按统一归因及06检查。退出D、恢复E适用；从失败现场保存证据再开新任务，不覆盖。

学习与阅读顺序：SkillRegistry.resolve/load_skill → SkillContextProvider → ContextAssembler；关注未选正文不注入、无执行权限。

```powershell
& $python -m mendtrace skills --user-root "$lab/skills" list
& $python -m mendtrace skills --user-root "$lab/skills" show user:diagnose
$selection = & $python examples/hands-on/lab.py task --root $lab --skill | ConvertFrom-Json
$task = $selection.task_id; $control = $selection.control
# 采用运行B的run行，追加下列两个参数（不再执行B中无skill的新task行）：
# --skill $selection.skill_selection --skill-user-root "$lab/skills"
```
可复制的完整注入命令：
```powershell
& $python -m mendtrace task run --task-id $task --managed-root "$lab/tasks" --database "$lab/facts.sqlite" --profiles "$lab/profiles.json" --verification-profile "$control/verification.json" --allow-api --model $env:MENDTRACE_MODEL --approval-plan "$control/approval.json" --skill $selection.skill_selection --skill-user-root "$lab/skills" --output "$control/api-report" --max-candidates 1
```
要验证旧hash拒绝，只修改独立 `$lab/skills/diagnose/SKILL.md` 后用旧selection show --expected-hash，保留旧正文以便比对；重新init恢复。Skill指导为“先读源与测试，禁止改测试”，与原任务配合；不能将它当系统权限。

## L10 Memory提案、人工确认与跨任务召回

- 功能：F012/F003/F006；子任务逐项见05映射。难度：基础；预计：20–30分钟（操作估计）。
- 真实API：离线管理否；注入体验是；Docker：是（受控run）；文件修改：候选src；控制面记忆；持久化：是。
- 准备：01环境及独立体验根，初始source为已提交缺陷，tests受保护；API案例先02，依赖前例失败则先排障。

步骤：执行下方memory代码。先propose/search，核实未确认无召回；亲自确认后再search；创建pin引用的新task运行。

预期及客观判据：确认前不返回，确认后匹配版本可检索；事件context.memory_loaded有来源；disable后不再注入；修订不能沿用旧确认。

允许变化：模型措辞、读搜顺序和工具次数。不得变化：保护路径、冻结测试、授权与证据要求。失败判定：违反上述硬判据，或声称成功但无实际文件/测试/数据库证据。内部安全分支仅以指定自动化测试辅助核验，不标为真实模型人工通过。

观察位置：证据C的state/approvals/计数、checkout diff、独立报告；本例无任务输出时记录终端和源码状态。常见失败先按统一归因及06检查。退出D、恢复E适用；从失败现场保存证据再开新任务，不覆盖。

学习与阅读顺序：MemoryStore.propose/confirm → retrieval.eligible/search → MemoryContextProvider；关注修订和repository/commit过滤。

```powershell
'add 是算术相加函数；只改 src 中业务实现，保留冻结测试。' | Set-Content "$lab/knowledge.txt" -Encoding utf8
$info = Get-Content "$lab/lab.json" -Raw | ConvertFrom-Json
$entry = & $python -m mendtrace memory --database "$lab/facts.sqlite" propose --repository-id $info.repository_id --commit $info.base_commit --content-file "$lab/knowledge.txt" | ConvertFrom-Json
& $python -m mendtrace memory --database "$lab/facts.sqlite" search --repository-id $info.repository_id --commit $info.base_commit --query add
# 你先阅读提案正文，再亲自执行确认：
$entry = & $python -m mendtrace memory --database "$lab/facts.sqlite" confirm $entry.id --revision $entry.current_revision --content-hash $entry.content_hash --human-confirmed | ConvertFrom-Json
& $python -m mendtrace memory --database "$lab/facts.sqlite" search --repository-id $info.repository_id --commit $info.base_commit --query add
$selection = & $python examples/hands-on/lab.py task --root $lab --memory-ref $entry.reference_id | ConvertFrom-Json
$task = $selection.task_id; $control = $selection.control
& $python -m mendtrace task run --task-id $task --managed-root "$lab/tasks" --database "$lab/facts.sqlite" --profiles "$lab/profiles.json" --verification-profile "$control/verification.json" --allow-api --model $env:MENDTRACE_MODEL --approval-plan "$control/approval.json" --memory $entry.reference_id --output "$control/api-report" --max-candidates 1
& $python -m mendtrace memory --database "$lab/facts.sqlite" disable $entry.id --revision $entry.current_revision
& $python -m mendtrace memory --database "$lab/facts.sqlite" search --repository-id $info.repository_id --commit $info.base_commit --query add
```
修订用 `memory update ID --revision 当前修订 --content-file ...`，输出新修订后须重新人工确认；删除用 `memory delete ID --revision 当前修订`，本地旧日志/导出可能仍有历史正文，删除不抹去外部副本。TTL可propose --expires-at填写Unix时间，cleanup清理过期项。此例仅存合成知识，不写真实私人内容。

## L11 冻结评测、报告核对与综合证据

- 功能：F005/F009；间接F001–F008；子任务逐项见05映射。难度：综合；预计：15–30分钟（操作估计）。
- 真实API：否；Docker：是（重新运行题目时）；文件修改：仅合成候选；持久化：是。
- 准备：01环境及独立体验根，初始source为已提交缺陷，tests受保护；API案例先02，依赖前例失败则先排障。

步骤：按下方F009说明使用已有数据与准入，summary只重算；对照报告patch、独立测试和固定分母。

预期及客观判据：8题协议证据与真实模型完全分列；坏证据降级；不因失败减少分母。本例不要求再跑完整8题。

允许变化：模型措辞、读搜顺序和工具次数。不得变化：保护路径、冻结测试、授权与证据要求。失败判定：违反上述硬判据，或声称成功但无实际文件/测试/数据库证据。内部安全分支仅以指定自动化测试辅助核验，不标为真实模型人工通过。

观察位置：证据C的state/approvals/计数、checkout diff、独立报告；本例无任务输出时记录终端和源码状态。常见失败先按统一归因及06检查。退出D、恢复E适用；从失败现场保存证据再开新任务，不覆盖。

学习与阅读顺序：EvaluationRunner.run → TaskController → summarize_run/ReportBuilder.inspect；看metrics.py和results.py，理解冻结分母。

```powershell
& $python -m mendtrace eval run --help
& $python -m mendtrace eval summary --help
```
若已有本地评测目录，先按其实际路径执行 `eval summary 实际输出目录`。新环境不能凭空指定admission；完整8题重建/准入需要 [F009操作说明](../development/F009-evaluation.md) 与 [数据集说明](../../evals/README.md) 中的真实Python接口，不存在虚构的 `eval init`/`eval --allow-api`。本轮优先复用工程已验证的8题证据，不要求你为体验重复整套评测。新环境想直接观察F009可运行确定性评测smoke：
```powershell
& $python -m pytest tests/integration/test_eval_docker_smoke.py -q --require-docker --docker-image-id $image
```
它会创建独立合成源、准入和单题运行，再核对坏证据降级；是自动化辅助观察，不是本人真实模型评分。完整数据集的8个ID与许可/hash以evals下真实文件为准。

## L12 多文件真实综合修复与恢复

- 功能：F001–F008/F011；可选F010/F012；子任务逐项见05映射。难度：综合；预计：20–40分钟（操作估计）。
- 真实API：是；Docker：是；文件修改：候选src/app.py及src/service.py；持久化：是。
- 准备：01环境及独立体验根，初始source为已提交缺陷，tests受保护；API案例先02，依赖前例失败则先排障。

步骤：重新init --multi，然后运行B并加索引参数，执行证据C；按恢复E再生成一次新根。

预期及客观判据：基线2 failed/1 passed，候选3 passed；diff恰好两业务文件、测试未动、Verifier verified；新根恢复到已知缺陷且旧证据保留。

允许变化：模型措辞、读搜顺序和工具次数。不得变化：保护路径、冻结测试、授权与证据要求。失败判定：违反上述硬判据，或声称成功但无实际文件/测试/数据库证据。内部安全分支仅以指定自动化测试辅助核验，不标为真实模型人工通过。

观察位置：证据C的state/approvals/计数、checkout diff、独立报告；本例无任务输出时记录终端和源码状态。常见失败先按统一归因及06检查。退出D、恢复E适用；从失败现场保存证据再开新任务，不覆盖。

学习与阅读顺序：TaskController多步骤 → 相同Dispatcher → 独立Verifier；关注多文件动作与事务不具跨外部副作用exactly-once。

```powershell
$lab = Join-Path $PWD ('.local/ho-multi-' + [guid]::NewGuid().ToString('N').Substring(0,8))
$selection = & $python examples/hands-on/lab.py init --output $lab --image-id $image --multi | ConvertFrom-Json
$task = $selection.task_id; $control = $selection.control
Push-Location "$lab/source"
& $python -m pytest tests -q
Pop-Location
& $python -m mendtrace task run --task-id $task --managed-root "$lab/tasks" --database "$lab/facts.sqlite" --profiles "$lab/profiles.json" --verification-profile "$control/verification.json" --allow-api --model $env:MENDTRACE_MODEL --approval-plan "$control/approval.json" --index-tools --repo-map-tokens 256 --output "$control/api-report" --max-candidates 1
```
冻结Prompt完整内容可用 `Get-Content "$control/task.json" -Raw` 核实；目标为“修复add和total的算术行为，保留tests，使用write_file并保留风格”。标准答案仅用于离线脚本和控制面审批，不进入真实任务正文；公开合成小题仍不能当真实仓库修复率。完成证据C后新目录init --multi复验初始失败，旧目录保留。

## L11补充：新环境可复制的八题重建命令（可选离线）

从项目根执行；固定镜像已准备，所有输出新建。此步骤只调用已知标准补丁和脚本，不使用模型API。运行完整8题需等待多个容器顺序完成，可先用 `case_ids=['SYN-D01']` 仅准入单题；不要在同一次成绩中更换冻结分母。

```powershell
$admission = Join-Path $PWD ('.local/admit-' + [guid]::NewGuid().ToString('N').Substring(0,8))
& $python -c "import sys; from mendtrace.evaluation.admission import admit_tasks; from mendtrace.execution.doctor import DockerCLI; r=admit_tasks(sys.argv[1],sys.argv[2],DockerCLI()); print({'eligible':r['eligible_case_ids'],'frozen':r['frozen']})" $admission $image
$evaluation = Join-Path $PWD ('.local/eval-' + [guid]::NewGuid().ToString('N').Substring(0,8))
& $python -m mendtrace eval run --admission "$admission/admission.json" --output $evaluation --model scripted
& $python -m mendtrace eval summary $evaluation
```

预期：按实际可准入题目保留固定分母，各题报告可复核；软件环境健康时8题均verified。任何失败/阻塞如实留在记录中，不删除重算分母。此流程依赖真实Docker；本轮复用历史八题，新增fixture的脚本闭环另测，不重复8题成绩。`eval compare`要求只改变一个增强的两份冻结运行；没有对应运行就不编造收益。
