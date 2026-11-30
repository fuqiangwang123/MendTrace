# G0 实际验证记录

核查日期：2026-11-29（Asia/Shanghai）。环境：Windows 11，Python 3.11.1，Git 2.51.2.windows.1。以下为正式工程 0.1.0 在 chore/bootstrap 首次提交前的验证，基准 8844c683af626ceef03ad31e6d34a9c234fc540b。最新提交、发布和 CI 状态见 PROGRESS.md。

## 当前结果

| 检查 | 实际结果 |
|---|---|
| 完整离线 pytest | 514 passed、1 skipped、1 deselected；515 个实际执行/跳过用例，加1个未选择 live 用例 |
| Ruff / compileall / pip check | 均通过 |
| 脚本模型 Demo | 执行完成；生成的 test_fib.py 另跑 1 passed |
| sdist / wheel / Twine | 构建通过，两种产物元数据检查通过 |
| 独立 wheel 安装 | 27 个包 Python 文件逐字节一致，CLI/Session 各模式检查通过 |
| wheel 附加 pytest | 43 passed、1 skipped、1 warning |
| 五个项目 Skills | 官方 quick_validate 全通过；本机 skills/list 发现五项 repo scope、无加载错误 |
| 技术资料 | 十二份各26节规格、38条直接依赖、六张目标架构 Mermaid 源码图、本地链接通过检查；未运行 Mermaid 渲染器 |
| 原始参考仓库 | 85个 tracked 文件哈希与阶段七一致，原 HEAD/状态保留 |

完整命令为 `python scripts/verify.py --demo`；该次内部执行 pytest、Ruff、compileall、pip check，并生成 JUnit。新增的 `scripts/check_engineering.py` 随后单独执行并通过，现已集成到 verify.py。真实原始命令及输出保存在本地初始化报告中，公共文档不发布个人机器路径。

Windows skip 原因为缺少 Unix resource 模块；live smoke 默认排除，未调用付费模型。wheel 的 warning 为 pytest 已导入 anyio 无法再次 assertion rewrite，不是失败或产品警告。

## 原有功能覆盖与证据边界

| 能力组 | 本次离线覆盖 |
|---|---|
| Agent Loop / Function Calling / 流式 / 重试 / fallback / usage | test_core、test_demo、test_litellm 等 Fake/Mock 测试 |
| 文件 / 搜索 / Shell / Todo | test_tools、test_shell、test_slash_commands；真实可信临时文件和本机 Bash |
| Plan / Permission / Hooks | test_plan_mode、test_permissions、test_hooks、test_safety_matrix |
| Context | test_core、test_context_rolling_summary |
| Session / Checkpoint | test_session、test_session_catalog_cli、test_checkpoints |
| MCP | 本地 stdio/HTTP fixture 的工具、资源和提示词测试；不代表外部服务验收 |
| 上游子 Agent / 工具并行 | test_multi_agent、test_core；不代表真实模型协作效果 |
| G0 命名与隔离 | 六个新增迁移用例，覆盖 argv、入口、变量优先级和状态位置 |

上游历史的508 passed/2 skipped不是本工程结果；当前完整运行保留有效断言并新增六例。实际模型只在原基线有最小读取历史，本轮没有重新验证真实模型、LiteLLM、外部 MCP、长上下文质量、Docker 或仓库修复率。

## 失败与修正记录

第一次沙箱回归：128 failed、386 passed、1 skipped、1 deselected，主要是本地通信、Git Bash 和硬链接受限；保留记录后在普通权限隔离目录重跑，同套断言通过。初次 Ruff 发现迁移导入排序/未使用导入及 subprocess 显式 check 问题，修正后通过。

Skill 校验首次因系统 GBK 默认编码失败，使用 Python UTF-8 模式后通过。Skills 协议首次沙箱探测超时，普通权限只读探测成功。wheel 首次校验因未激活独立环境而找不到 console script，为验证进程补入独立 Scripts 路径后通过；未修改系统 PATH。

默认 CI 继承三 OS × Python 3.10—3.13 矩阵，并增加文档验证、构建和 wheel 检查。远端尚未运行，不能声称全平台 CI 已通过。

最终发行包内容审查另发现 sdist 曾带入 `.local/public-snapshot/.env.example`（只有占位示例，没有真实密钥）。已将示例的 Git 忽略例外锚定到根目录，并为 sdist 配置明确文件范围与私有目录排除。新增 `scripts/check_distribution.py`，检查两种发行产物的私有状态边界与必要工程文件，纳入构建 CI；修正前失败记录保留，修正后重新构建验证。
