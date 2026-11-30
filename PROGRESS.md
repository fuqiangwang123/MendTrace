# MendTrace 工程进度

更新：2026-11-30（Asia/Shanghai）。版本：0.1.0源码快照，未发布PyPI或Release。当前策略：独立Git开发基线（方案B），根提交7f62565f3f8e1c7f9339a5899777923978dc8ff4已成功推送至origin/main，GitHub作者及提交者均关联fuqiangwang123。旧上游版本为CoreCoder0.23.0 / 8844c683af626ceef03ad31e6d34a9c234fc540b；旧MendTrace初始化e8c4837及完整历史均在仓库外私有备份，不导入新仓库。

## 当前任务

用户批准完整备份后建立独立开发基线，保留全部G0工程成果与许可，旧远端由用户自行处理。用户已提供新空仓库 https://github.com/fuqiangwang123/MendTrace ，核验为账号fuqiangwang123所有、公开、空仓库且具有ADMIN权限。gh浏览器登录及账号核验完成，项目级提交姓名wfq与用户确认邮箱已配置，不修改全局身份，不在报告中显示私人邮箱。

独立根提交包含118个经逐项审查和扫描的文件，作者关联及关键远端文件哈希已核验。最初推送因OAuth缺workflow scope被拒绝；授权换取令牌曾网络超时，后仅为当前进程使用现有本机代理并完成设备授权，实际权限已包含workflow。凭据由系统keyring管理，报告不记录邮箱或Token，不改系统代理或全局Git身份。

用户明确要求incoming_specs/不上传，已添加根目录忽略规则，该目录从未纳入提交。本进度与忽略规则作为独立文档提交同步，真实CI状态以对应提交的Actions记录及本地交接报告为准。

## 当前实现

保留Agent/LLM/Context/Tools、Plan/Permission、Hooks/MCP、Session/Checkpoint、流式、usage、重试等上游内核。G0新增为命名迁移、独立环境、工程文档、12规格/依赖、ADR、5个项目开发Skills、VS Code、测试与CI。与上游工作明确区分，未声明全部原创。

## 验证与已知问题

本轮完整离线验证515 passed、1 skipped、1 deselected（74.03秒），Ruff、compileall、pip check、文档及依赖DAG校验、离线Demo通过；证据位于.local/verification/run-jkvrgwkt/。Windows跳过resource，真实模型live未选择。独立wheel与发行包检查证据、备份核验及当前发布门槛见.local/handoff/independent_baseline_report.md。

完整备份包含20,701文件/259,640,068字节，SHA256副本比对、bundle及独立恢复通过。项目级user.useConfigOnly已启用；gh便携版2.106.0已核验并登录正确账号，origin指向已核验新仓库。提交和CI实际结果后续更新，不将既有旧历史作为新基线提交。

旧远端CI的构建、lint、Ubuntu/macOS通过，四个Windows矩阵因CLI路径假设失败。本轮改用sysconfig scripts路径，保留原帮助一致性断言。新仓库根提交运行46441860661中四个Windows矩阵通过；Ubuntu单测516 passed、1 deselected，但后续Ruff因示例脚本可执行位缺失报EXE001。定位到新Git初始化时examples/plan_hooks_demo.py为100644后修正为100755，保留shebang和脚本内容，不降低检查。

修复提交c5d11272d52db149e0d57300d5fbb33ad33c9fd6的完整CI运行46442673211已真实结束并成功：14/14任务通过，0失败，覆盖Windows/Ubuntu/macOS × Python3.10—3.13、lint及发行包安装校验。旧两轮被新提交取代的CI已取消，失败日志保留，不冒称旧运行通过。本记录仅同步已完成验收事实，不改变已验证代码；后续提交状态以GitHub Actions为准。

真实模型、Docker、外部MCP、效果评测和Mermaid渲染未验证。

## 业务范围与下一步

F001—F012全部未实现，顺序和依赖仍以PLANS与规格索引为准。不自动进入业务开发，不创建CONTRIBUTORS.md。

初始化代码、身份、公开发布、安全检查及完整CI已验收，incoming_specs忽略规则已同步。下一步仅在用户另行授权后开展F001，不自动进入业务开发。任何旧历史恢复只从已核验备份进行，不覆盖远端。
