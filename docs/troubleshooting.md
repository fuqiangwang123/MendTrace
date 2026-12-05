# 故障排查

| 现象 | 检查与处理 |
|---|---|
| 找不到 mendtrace | 确认虚拟环境安装成功；用 `python -m mendtrace --help` 核对当前解释器，不依赖另一个环境的 CLI |
| PowerShell 激活受限 | 直接调用 `.venv/Scripts/python.exe`，不需要修改系统策略 |
| Shell 测试找不到 bash | Windows 安装并配置可信 Git Bash；确认当前进程 PATH |
| API 401/403、404、429 | 分别查凭据/权限、模型/端点、速率/余额；只保存脱敏错误，不自动充值或无限重试 |
| 模型配置不生效 | chat 进程变量优先于 .env；task 仅显式可信文件和 MENDTRACE_*，且真实模式需要 --model 和 --allow-api |
| DeepSeek 多轮工具协议不兼容 | 当前仅支持显式 THINKING_MODE=disabled；不支持私有推理持久化协议，服务可用性需另验 |
| Docker API 无法连接 | 检查 Docker Desktop Linux 引擎、`docker version` 和显式 endpoint；缺引擎不能以宿主回退 |
| image/profile 拒绝 | 需要实际不可变 sha256 ID、兼容 worker 协议和可信验证 Profile，不能直接填可变 tag |
| 容器缺项目依赖 | 先构建包含所需依赖的可信镜像；受控容器禁网，不会自动下载任意依赖 |
| 输出目录存在 | 换全新目录，保留原报告与数据库；不要直接覆盖旧运行 |
| 审批拒绝 | 核对工具、规范化参数、允许路径、策略版本和前置哈希；不使用全局放权绕过 |
| Session 损坏 | `--inspect-session ID` 离线核对；先保全原始文件，不用空文件覆盖 |
| unknown 或恢复拒绝 | 检查 task show 和 resume --inspect、版本/候选哈希与资源证据；未知写入不自动重放 |
| Skill 陈旧/重名 | 使用 user:/project: 限定名与当前 content_hash；重新审阅，不自动升级旧选择 |
| Memory 搜不到 | 核对仓库、commit、TTL、状态及人工确认修订；未确认内容默认不召回 |
| Windows 测试路径过长 | 使用 `python scripts/verify.py --short-temp` 的独立短临时目录，不修改断言 |

报告 verified 只覆盖冻结测试，stopped/blocked/unknown 不表示成功。复现问题需记录版本、平台、命令（去除秘密）、脱敏错误和实际返回码。模型文本、历史测试数据和当前运行结果不可混用。[安装](quickstart.md) · [使用](usage.md) · [配置](configuration.md)。
