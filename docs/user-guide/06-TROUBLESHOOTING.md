# 排障与问题反馈

先保留现场，不改断言、不删除数据库、不重新用同一输出目录覆盖证据。确认正在用项目.venv、develop版本、受控目标为独立source而非MendTrace主目录。

| 现象 | 如何定位与处理 |
|---|---|
| Python/包不存在 | 用绝对解释器路径；pip check；核对>=3.10及editable安装 |
| Docker unavailable | 检查Desktop Linux engine与docker version Server，禁止宿主回退 |
| trusted_worker_image_contract_mismatch | 用build_executor产生的固定ID，普通Python镜像不具worker契约 |
| baseline未复现 | 检查source未被手改、测试ID/保护hash、镜像及冻结commit |
| controlled_run_failed | 终端故意只给安全代码；看task show、events、report，不打印Config或供应商完整敏感payload |
| API 401/403/404 | 核对Key存在性、权限、模型名和endpoint；不重复撞请求，不在反馈里粘Key |
| API 429/余额不足 | 供应商控制台区分限流/额度；停止或等服务恢复，不自动购买 |
| 模型只说完成/工具选择错误 | 看实际actions和diff，不能凭文本通过；script成功而模型不遵循精确参数可先记模型/Prompt问题 |
| 审批未匹配 | write_file/edit_file、参数、前置hash必须完全相同；task approve不自动执行，不放宽策略 |
| skill/hash或memory引用失败 | 新task冻结时绑定引用；修订、TTL、commit、禁用都会影响召回；不要改旧TaskSpec伪造恢复 |
| Windows路径深度导致runner失败 | 新建更短独立.local输出目录保留原失败，不修改全局环境、不删旧日志 |
| 输出目录已存在 | 换新目录，保留旧证据；终态任务需新task |
| Git统计测试因model_factory草稿失败 | 不删除草稿；公开源码快照排除未知文件验证，记录原环境限制 |
| mypy报告错误 | 当前无既定类型门禁；本轮诊断结果见audit，不能把Ruff/compile当完整类型通过 |

## 反馈模板（复制到私人记录填写）

```text
案例编号/功能编号：
项目版本（git rev-parse HEAD）：
Python/Windows/Docker版本：
模型/provider与Base URL主机（不含密钥或私有路径）：
操作目录与脱敏命令：
完整复现步骤：
预期结果：
实际结果/验收状态：
错误码与脱敏错误信息：
task_id及数据库状态：
事件/报告/测试输出位置：
Git diff/文件变化（去敏感）：
是否稳定复现/次数：
scripted同条件是否复现：
是否需修复/复测结果：
补充说明：
```

反馈问题时附实际错误与最小复现；日志、截图和diff先去API Key、Token、认证头、私人路径/知识。不要提供.env、整个数据库、全量环境或私有Session。保留本地原始证据，仅分享脱敏部分。人工体验与工程门禁分开记录。当前类型和压力结果见工程验证，main集成以PR和CI状态为准；本版本不发布PyPI或服务器。
[阅读入口](00-START-HERE.md) · [验收表](05-ACCEPTANCE-CHECKLIST.md)
