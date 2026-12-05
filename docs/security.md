# 安全边界

普通 chat 拥有宿主文件和进程能力，仅用于可信目录。工具批准、Plan、Hooks 和提示词不是 OS 沙箱；用户批准 Shell 或第三方 MCP 可能产生仓库之外的影响。chat 会向上查找 .env；不要在不可信目录运行。受控任务不搜索目标 .env，模型凭据只保留在控制面。

## 受控任务的信任分层

TaskSpec/Issue、仓库源码、工具输出、Skills 和 Memory 都是输入，不具有授权能力。可信控制面登记执行/验证 Profile、固定镜像、资源限制和精确操作审批；任务 JSON 只能引用 Profile ID。外部上下文不得扩大路径、网络或工具权限。

Docker worker 使用实际不可变 Linux 镜像、非 root、无网络、只读根、drop capabilities 和 no-new-privileges。基线只读，候选仅在批准文件/目录内写入；不挂载宿主用户目录、Docker socket、密钥、控制数据库或源 .git。Docker 权限本身属于高权限宿主能力，镜像与守护进程必须可信。容器不是绝对对抗恶意内核攻击的保证。

路径校验拒绝越界、链接、硬链接、非法相对路径和保护范围覆盖，读取/写入结合哈希与归属核对。受控命令用可信登记的固定 argv，不能用任务文本任意提供 shell。精确审批绑定工具、规范化参数、策略版本和前置哈希；同一意图换参数不自动继承批准。

## 验证、资源和恢复

独立验证使用固定基线加允许补丁，在新工作区核对冻结测试、runner/config 和资产哈希。拒绝零测试、测试集合或异常 skip/xfail 变化、测试篡改与缺证据成功；候选自己生成的测试不能作唯一裁判。verified 只说明冻结验收规则通过。

Profile 限制 CPU、内存、进程、tmpfs 和命令超时；TaskSpec 限制请求、轮数、Token 和任务时间。取消需持久化并在检查点停止，收到取消请求不等于所有资源已退出。恢复核对 lease/generation、实际容器状态及候选哈希；未知副作用保留 unknown，不盲目重放或回退宿主。

## 凭据、日志和扩展

.env、产品状态目录和原始报告应私有保存；提交前检查忽略规则与跟踪状态。不要用 CLI 参数传真实 Key，以免进入进程列表或历史。Redactor 对已登记秘密与常见格式脱敏；脱敏不能保证识别任意个人数据，公开报告前仍需人工审阅。Session 导出可含用户文本，Undo/日志/工件/Memory 均可能含敏感代码。

工具输出有预览、单动作与任务工件限额；截断或捕获失败应保留事实，不能伪装为完整证据。Skill 正文和资源只是不可信指导，不执行附属脚本；Memory 需人工确认并按仓库、版本和 TTL 过滤，两者都不能授予权限。

## 可复现检查

```powershell
python -m pytest tests/unit tests/integration -q
python scripts/check_engineering.py
python -m build
python scripts/check_distribution.py
```

默认 Docker 用例可能跳过；安全相关容器修改必须另按 CI 指定列表加入 --require-docker 与实际镜像/endpoint 验证。文件名与凭据模式扫描只是补充，不能证明绝无秘密。若真实凭据公开，应立即撤销/轮换；普通删除或新提交不会从 Git 历史移除数据。不要在公开 Issue 粘贴秘密。
