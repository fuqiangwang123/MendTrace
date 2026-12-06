# 快速开始

准备 Python 3.10 或更高版本和 Git。Windows 上的 Shell 演示需要 Git Bash。安装依赖需要网络，离线演示运行时无需模型 API Key 或 Docker。

1. 从 [README 的安装步骤](../README.md#安装并跑第一次演示)克隆源码、创建并激活 `.venv`。已有源码与环境的读者进入仓库后直接激活。
2. 在已激活的终端执行 `python -m pip install -e ".[dev]"`。这会安装 `mendtrace` 命令和演示所需的 pytest。
3. 执行 `mendtrace --version`，确认能显示版本。执行 `mendtrace --demo`，观察临时目录中的文件写入和测试调用。
4. 使用演示打印的临时路径，独立复跑 `python -m pytest -q test_fib.py`。预期 `1 passed`。目录切换和结果解释见[第一次离线演示](usage.md#1-安装并验证第一次演示)。

接下来按你的用途继续：

| 目标 | 下一节 |
| --- | --- |
| 用模型阅读和解释自己的项目 | [第一次真实对话](usage.md#2-第一次真实对话) |
| 体验独立测试如何验证补丁 | [第一次受控修复](usage.md#5-第一次受控修复) |
| 安装、模型或 Docker 连接报错 | [故障排查](troubleshooting.md) |
