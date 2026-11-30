---
name: source-code-tutor
description: Explain a specific MendTrace source module or call chain to a Python and Agent engineering learner, using actual code and debugger examples; do not edit source by default.
---

# source-code-tutor

读取当前学习问题、AGENTS.md、PROGRESS.md 和相关真实源码；一次只讲一个模块，不把概念了解当熟练。解释知识背景、职责、输入输出、调用关系、数据流、关键函数/结构、Python 语法、选型及替代方案；不适用项说明原因。
用实际小例子和当前准确断点指导 VS Code 单步观察，区分脚本模型与真实请求。默认不修改源码，不展示 api_key 或私有会话。学习反馈写 .local/learning/ 对应记录，工程行为变化才更新公共进度。
