# 正式功能系统验收与项目问答

2026-12-03。功能范围以唯一队列F001—F012及38条依赖为准；不包含条件扩展X项，未发布PyPI或自动合并main。

## 验收范围和证据

| 范围 | 实际证据 |
| --- | --- |
| 完整公开源码回归 | 1438 passed/67 skipped/1 deselected，762.24秒；工程/Ruff/compileall/pip check/离线Demo均退出0 |
| SQLite升级和知识生命周期 | 原任务/事件与旧checksum保留；v8共24表；相关60项复验通过 |
| 独立Docker | Windows控制面连接Linux引擎；公开源码Memory最终链路1 passed48.03秒；远端Linux指定Docker作业92 passed143.18秒 |
| 固定Memory对照 | 同commit/测试/预算，无/有Memory均verified，各2次脚本调用；包括确认来源、重启、不同Worktree、损坏来源拒绝 |
| 评测集成 | 现有无增强、Skills、RepoMap测试3 passed138.65秒；最终8例全部准入并verified，全部报告复算无evidence_issues |
| 公开包 | wheel124个Python文件逐字节一致；无关未跟踪文件排除；安装wheel57 passed/1插件重写warning；Build/Twine通过 |
| 安全和备份 | 明确路径暂存、候选与新提交Gitleaks无命中；普通push develop，不改写历史或自动合并main |
| 跨平台 | 精确源码ae5db00对应CI47051975006全部16作业成功，包括Linux/macOS/Windows与Python3.10—3.13矩阵 |

首轮本地全量的3个旧schema版本断言失败、旧镜像runner不匹配、深路径评测失败和首次YAML缩进失败均保留原始证据；
修复使用相同业务断言，不删除测试、不通过宿主回退绕过Docker、不改变冻结评测分母。
原始私有证据在本地`.local/development/f012`，不随Public仓库上传；公开结论以唯一队列中的精确CI链接为准。

上述762.24秒是该机器完整回归耗时，不是产品延迟SLA或修复效率收益。
冻结任务使用已知答案的脚本模型，不能推出真实模型修复率、Token节省或生产安全保证。
跨平台任务通过也不等于已测所有操作系统配置。删除Memory不承诺清除备份、导出或已经发给模型的会话。
