# 问题清单（2026-12-03）

## AUD-001 / P2 / 已修复，公开源码完整回归通过

- 位置：mendtrace/config.py:30，Config.api_key 字段。
- 复现：使用假密钥构造 Config，然后 repr(config)，修复前对象文本包含该值；不需要网络调用。
- 根因：dataclass 字段默认 repr=True，ControlledConfig 已防护而通用 Config 未防护。
- 影响：将配置对象用于诊断或日志可能泄露密钥；本轮未证实已发生真实泄露。
- 修复：field(default="", repr=False)，保留 API 读取行为。
- 验证：tests/test_config_secret_repr.py 对 Config/ControlledConfig 参数化测试，断言凭据仍能读取、repr 不含凭据及 api_key 字段；局部 2 passed。全部回归结果见 TEST_VERIFICATION。

## AUD-002 / P3 / 主要入口已修复，历史正文保留

- 位置：docs/architecture.md、docs/target_architecture.md、PLANS.md 第6节、docs/development/dependencies.md。
- 复现：架构原文声称不存在 TaskController/SQLite/Docker/Memory，实际对应模块已存在；依赖原文称 jsonschema/PyYAML 尚未接入，pyproject 已登记。
- 根因：开发完成后早期设计状态未标明历史时点。
- 修复：当前架构补充实际调用和数据流，目标架构与 PLANS 标明设计时点，依赖列表同步 pyproject。其他规格/ADR 的“未来/未实现”属于尚待逐份核对的历史叙述，不能视为已经全部更新。
- 验证：对照实际模块、CLI 与 pyproject，执行工程文档链接检查及 diff 检查。

## 未计作代码缺陷的发布缺口

真实模型效果未测、公开评测 CLI 仅支持 scripted；现有未跟踪 model_factory 草稿不纳入本轮修复/公开包。全量类型检查、压力测试、所有核心文档全文复核仍未完成。详见 RELEASE_READINESS 和 NEXT_STEPS，不用这些缺口人为增加缺陷数。

## AUD-003 / P3 / 已修复，相关测试通过

- 位置：scripts/check_engineering.py 的文档链接检查（public_link_exists）。
- 复现：将完整公开仓库快照放在任意 `.local/public` 父路径下运行工程检查，所有正常相对文档链接被报 invalid public link。
- 根因：原逻辑在绝对路径所有 components 中查 `.local`，混淆宿主父目录与仓库内私有内容。
- 修复：先验证链接位于仓库根内，再仅检查相对仓库路径的 `.local` components；保留存在性检查，resolve 后的逃逸仍拒绝。
- 验证：tests/test_audit_public_links.py 正向覆盖父目录为 `.local`，负向覆盖仓库内私有目录、越界及缺失链接。与配置回归组合4 passed；原工作区工程检查64文档/117链接无问题，Ruff通过。

三项修复的最终源码516edb6通过CI47073537419全部16作业；新增4个用例已在完整矩阵执行。历史设计正文及全项目审阅覆盖限制仍按AUDIT_REPORT披露，不把CI绿色当作所有潜在缺陷已排除。
