# ADR 0004-execution-and-verification: Docker 执行与独立验证

状态：已确认的历史设计决定；正文的未来/未实现指设计时点，当前实现与验收以唯一任务队列、PROGRESS.md 和 docs/audit 为准。

## 背景

Worktree 保护基线但不提供安全隔离。

## 候选

宿主命令、Docker Linux 执行、整体迁移 WSL/远程。

## 决定

Windows 控制面保留，未来 Docker 统一文件/命令执行，缺引擎 blocked，无宿主回退；新环境独立 Verifier。

## 优缺点与影响

隔离凭据与候选改动；镜像、挂载和资源限制需实测，不能承诺任意恶意代码绝对安全。当前未实现。

## 证据与复审条件

来自阶段七总方案、功能规格和本轮用户确认。Docker 实测不满足已确认边界时由用户确认替代。
