# MendTrace 工程进度

更新：2026-11-30（Asia/Shanghai）。版本0.1.0；未发布PyPI/Release。
当前阶段：正式开发前置准备；F001–F012仍未开始。权威状态见
[任务队列](docs/development/task_index.md)，范围/依赖以PLANS及阶段七规格为准。

## 已核验基线与授权

- 独立根7f62565f3f8e1c7f9339a5899777923978dc8ff4已发布；后续发布记录1b77f839，
  可执行位修复c5d11272d52db149e0d57300d5fbb33ad33c9fd6已在本地/远端main一致核验。
- 当前从该干净基线建立develop；最初.gitignore/PROGRESS修改已由1b77f839保留，不覆盖或丢弃。
  原上游CoreCoder0.23.0/8844c683af626ceef03ad31e6d34a9c234fc540b、MIT及准确来源保留；
  旧Git链与完整备份仅本地，不重新导入、不重写历史。
- 正式远端为https://github.com/fuqiangwang123/MendTrace.git，Public已由用户明确确认；
  Private不再是push条件。项目Git身份已核验，不记录私人邮箱/Token。
- 用户已授权合格子任务真实commit及普通push develop；禁止强推、改远端历史、自动merge main、
  改可见性。开发备份不等于产品自动push目标仓库。

## 本次准备成果

- 17份原始输入本地归档/hash；incoming_specs仍忽略，不上传。
- 十二份原26节规格保留，增量补充需求；逐条映射见
  [requirement_mapping](docs/development/requirement_mapping.md)。
- 唯一queue展开74个子任务，保留12功能/38直接依赖；实现授权全部false。
  F003基础与后置真实恢复门槛分开，避免依赖环和提前宣称恢复完成。
- AGENTS/PLANS/公共workflow/相关开发Skills已按最新授权统一；新增continuous-development，
  仅调度/恢复入口，不实现产品Skills Runtime。ADR0008记录冲突处理与授权。
- 现有CI增加develop/PR、并发取消和文档轻量门禁；产品代码、原测试未改。
- 自动化只保存草案/锁协议/checkpoint与学习模板，未创建或启用定时任务，未实现锁服务。
  没有设置开发周期、每日投入、期限，没有额外付费API/额度购买或系统设置变更。

## 验证与限制

计划调查阶段普通权限完整离线515 passed、1 skipped、1 deselected（73.25秒）；
Ruff/compileall/pip check与39文档/77链接/12规格/38依赖通过。
受限沙箱128 failed/387 passed记录保留，失败涉及本地通信、Bash和硬链接；
普通权限同断言复核通过，测试服务异常提示保留，不伪造完全无诊断。

本次准备变更：完整离线515 passed、1 skipped、1 deselected（74.08秒）；
Ruff/compileall/pip check及工程检查通过，6个Skills官方quick_validate通过；
17个CI分流/隐私路径/队列环/未知依赖/重复ID/假完成负向场景通过。
41份文档、94链接、12规格、38功能依赖、74子任务图检查通过。
53个产品/原测试Python文件和17个原始输入hash未变。
构建先因当前环境无Hatchling而失败，保留记录；随后仅在临时隔离环境使用既定Hatchling1.27.0，
sdist/wheel、Twine及私有目录排除检查通过，项目运行依赖未改。
公开候选121文件Gitleaks无命中；不能据无命中保证绝对无秘密。
基线CI46442673211后续真实查询completed/success；准备提交的SHA、push及CI另在收尾记录，
不把main基线成功冒称本次develop成功。
Actions用量API返回404并提示user scope不足，记UNVERIFIED；不扩scope或购买额度。
模型本地配置gpt-6.1-sol/high与缓存选项已检查，实际聊天/自动强度切换仍UNVERIFIED；
无automation_update入口，不伪造已配置或已切换。

## 当前实现和下一步

已有Agent/LLM/Context/Tools、Plan/审批、Hooks/MCP、Session/Checkpoint、流式/重试等内核继续复用；
SQLite任务真源、Docker执行、独立Verifier、领域评测、产品Skills/RepoMap/Memory尚未实现。
真实模型、Docker、外部MCP和新增效果未验证，Mock通过不等于真实修复率。

准备验收后停止。首项可申请的是F001.1/High人工监督试运行，须后续明确授权；
模拟中断/恢复、互斥及Git收尾由用户验收后才讨论创建唯一写入型定时任务。
