# 依赖与重建

使用 Python >=3.10，Windows G0 实测解释器为 Python 3.11.1。pyproject.toml 是直接依赖/构建依赖真源，未迁移到 uv/Poetry。

安装：`python -m pip install -e ".[dev]" build twine`。项目运行依赖 openai、rich、prompt_toolkit、python-dotenv、jsonschema、referencing 和 PyYAML，约束以 pyproject.toml 为准；可选 LiteLLM 未默认安装。

`requirements/dev-windows-py311.txt` 记录本机验收的精确依赖版本，去除 editable 路径及认证信息。Windows/Python 3.11 可先安装该快照再 `pip install -e . --no-deps`；其他 OS/Python 版本由 CI 按 pyproject 解析并打印实际版本，不将平台快照称为通用 lock。

build/twine 是开发验证工具，非产品运行依赖。构建后必须在另一虚拟环境与非源码目录验证 wheel；editable 安装通过不足以证明 wheel 完整。
