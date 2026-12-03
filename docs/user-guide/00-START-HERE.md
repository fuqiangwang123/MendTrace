# MendTrace 中文用户指南

适用：0.1.0 develop，2026-12-03。工程测试与真实用户验收分别记录；所有真实模型案例初始均为“待人工验收”。本轮助手没有调用真实模型。当前不是已发布正式版本。

先在 VS Code 中打开 MendTrace 项目文件夹并新建 PowerShell 终端（终端应已在仓库内），第一条命令：

```powershell
Set-Location (git rev-parse --show-toplevel)
$env:PYTHONUTF8 = '1'
.venv\Scripts\python.exe -m mendtrace --version
```

已有虚拟环境无需重建。先完成 L01 离线启动，再 L02 配置阅读、L03 真实基础交互。受控体验按 L04→L05→L06→L07→L08→L09→L10→L11→L12 顺序推进。时间是人工操作估计，非实测性能：基础案例约1–2小时，综合与排障约1–2小时，按自己的进度拆分，不设工期。

| 文档 | 用途 |
|---|---|
| [01 快速入门](01-QUICK-START.md) | Windows 安装、离线启动、Docker准备、更新 |
| [02 模型配置](02-MODEL-CONFIGURATION.md) | DeepSeek、显式配置、预算与凭据 |
| [03 功能手册](03-FUNCTION-MANUAL.md) | F001–F012 的操作与源码入口 |
| [04 体验实验](04-HANDS-ON-LABS.md) | 12个可操作案例，含2个综合案例 |
| [05 验收表](05-ACCEPTANCE-CHECKLIST.md) | 74子任务逐项映射、可填写记录 |
| [06 排障](06-TROUBLESHOOTING.md) | 失败归因与反馈模板 |
| [07 学习路线](07-LEARNING-ROADMAP.md) | 先体验后阅读，7阶段 |
| [08 架构](08-ARCHITECTURE-GUIDE.md) | 图、数据流、实际边界 |

人工资源在 [examples/hands-on](../../examples/hands-on/README.md)。生成器只创建新目录，不读取API配置、不调用模型、不删除旧文件。`task run --allow-api` 与 `chat` 才是你后续主动运行的真实模型入口；不要将 scripted 的 verified 填成真实模型已通过。

项目保留上游 MIT 许可与来源说明，继承内核与个人增量见 [UPSTREAM](../../UPSTREAM.md)。工程结果和剩余门禁见 [审计](../audit/RELEASE_READINESS.md)。main、标签和正式 Release 等待你完成验收后另行决定。
