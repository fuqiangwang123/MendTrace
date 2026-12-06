# 快速开始

需要 Python >=3.10、Git。CI 配置覆盖 Windows、Linux、macOS 与 Python 3.10–3.13；实际运行结果请查看对应提交的 Actions，配置矩阵不代表每次本地均已验证。Windows 的 bash 工具需要 Git Bash；受控任务需要 Docker Linux 引擎。

从仓库根目录执行：

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
.venv\Scripts\python.exe -m mendtrace --version
.venv\Scripts\python.exe -m mendtrace --help
.venv\Scripts\python.exe -m mendtrace --demo
```

Linux/macOS 使用 `.venv/bin/python`。离线 demo 会建立临时项目，以 ScriptedLLM 驱动写入和 pytest；查看实际工具输出，不能把最终文本当测试证据。

需要真实模型时，在可信目标项目配置 `.env`，参考[配置](configuration.md)；先确认 `git check-ignore .env` 有规则且 `git ls-files -- .env` 无输出。激活环境后在该可信目录运行 `mendtrace chat`，输入“读取 README 并解释入口”。这一步可能产生费用，本地离线验证无需执行。

受控修复先连接 Docker Desktop 的 Linux 引擎：

```powershell
docker version
python scripts/build_executor.py --result-file .local/executor.json
mendtrace doctor
mendtrace demo repair --case SYN-D01 --scripted --image-id sha256:<实际镜像ID> --output <全新目录>
```

构建结果包含实际不可变 image_id；输出目录必须全新，旧报告应保留。成功的判定来自独立验证报告，而非模型回答。缺 Docker 时不会回退宿主。[下一步操作](usage.md) · [故障排查](troubleshooting.md)。
