# 持续开发启动与一次性客户端配置

2026-12-01。用户已授权全部正式任务，队列执行授权已下发，不要求逐项人工批准。
周期每6小时一次；唯一写入型任务；固定项目/develop；只用ChatGPT Plus中的Codex额度。
项目.codex/config.toml固定gpt-6.1-sol/High、chatgpt登录、workspace-write+网络与auto_review。
这些是项目默认，不证明当前或定时会话已加载；当前交互权限与未来定时权限必须分开验证。

## 当前可验证条件

- Git分支develop与Public远端已核验；main不自动合并。
- Python/SQLite、原离线测试、工程/敏感检查可用；Docker命令未找到，F007/F008真实验收后续可能blocked。
- scripts/development_guard.py与test_development_guard覆盖真实多进程竞争、持有者崩溃、
  原子checkpoint失败保全、owner检查与任务选择；不是产品SQLite任务恢复实现。
- 登录状态通过codex login status确认ChatGPT；动态任务强度未知时统一High，不频繁等待人工升级。
- 原生Scheduled界面已实际创建并保存唯一“MendTrace持续开发”，显示已开启、每6小时、下次今天18:30。
  高级配置读回在此电脑运行、GPT-6.1 Sol、高、重要更新、每轮新聊天关闭；没有修改系统/全局设置。
  界面未暴露内部任务ID，按唯一名称和真实保存状态定位，不伪造ID。
- 创建后的聊天仅确认计划已保存，不是项目开发首轮；首次实际调度的cwd/命令/写入/测试/Git权限仍待验证。
  该聊天底部显示完全访问，只是UI配置证据。额度后重新调度能力尚未实测。

## 后续核验与维护入口

在本机桌面客户端的Scheduled/计划任务入口，检查并复用同名已有任务，避免重复创建。
名称MendTrace持续开发；本版界面没有单独项目目录选择，Prompt明确固定已保存的本机项目绝对路径并要求访问失败即停止；
分支develop；频率每6小时；模型GPT-6.1 Sol；推理High；使用ChatGPT登录。
权限采用受支持的项目配置/自动审批，保留系统安全机制；不要为方便关闭所有安全检查，
若项目配置尚不受信任，在客户端信任这个已审阅项目即可，不扩大到无关私人目录。
粘贴下节Prompt并保存，再用Run now验证真实任务ID、目录/权限/模型和首轮结果。
本地运行开关已启用；目录通过首轮实际命令核验，未验证前不宣称已访问成功。不能改用网页云任务冒充本机执行。
无需重新批准常规设计/代码审查；此步骤只解决当前工具缺失的实际客户端配置。

## 通用任务Prompt与已保存版本

已保存版本在开头明确将cwd设为已保存的本机项目绝对路径，核验项目/分支/远端；
本机界面配置与首次运行证据保存在忽略的.local/development/schedule_state.json。以下为等效维护模板。

使用上述MendTrace本地持久工作区，在develop上执行$continuous-development。
首先读取AGENTS.md、PLANS.md、PROGRESS.md、docs/development/task_index.md与workflow.md；
检查Git status/diff/log/HEAD、远端、用户改动和本轮锁。用scripts/development_guard.py持锁，
优先恢复已授权IN_PROGRESS/待备份或CI任务，否则选择依赖全部验收的最高优先级PENDING子任务。
每轮只完成一个有界子任务：真实源码/已有能力核验、保存设计、必要测试、增量实现、集成回归和适用
Agent Evaluation/Docker/SQLite验证，专门进行代码及测试质量审查，自行修复重测。
更新中文学习文档、唯一queue与PROGRESS，真实Conventional Commit并普通push已核验Public远端develop，
核对远端SHA和CI；未通过不标COMPLETED、不放行依赖。禁止force/main自动合并/改历史/改可见性/
覆盖用户修改/泄露秘密；保留许可证与准确来源。关键步骤保存原子checkpoint，结束释放自己的锁。
固定GPT-6.1 Sol；动态切强度未验证时统一High，实际不可读UNVERIFIED，不能虚构切换。
只用当前ChatGPT Plus订阅内Codex额度：禁止Credits购买、充值、API Key模型调用、升级或账户规避；
额度耗尽保留现场结束，不高频重试，后续触发再恢复。常规设计/审查不要求人工批准，只有重大安全/
破坏性/未经授权费用/凭据或重大架构冲突才暂停受影响任务；其他独立就绪任务可以继续。
全部正式任务完成后停止，支持时停用该计划任务；不支持则明确通知用户，不假称已停用。
