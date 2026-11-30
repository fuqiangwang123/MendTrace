# G0 工程变化与源码阅读

G0 从固定 CoreCoder 基线建立独立产品，不实现 F001—F012。上游历史、许可、Agent Loop、工具算法与协议测试保留。

## 包和入口

`corecoder/` 迁为 `mendtrace/`，同步 imports、测试 mock 路径、示例、metadata 和 wheel 清单。console script 与 `python -m mendtrace` 均调用 `cli.main`。`main(argv=None)` 把显式参数复制为局部列表；如果首项为 `chat`，去掉该路由词再交给既有 argparse。嵌入调用 `main(["--version"])` 不修改进程的 `sys.argv`。

这里涉及 Python 的可选参数、列表复制、模块入口和 console entry point。暂不引入受控任务路由模块，未来 `task` 仍按规格实现。

## 状态目录

`paths.state_home()` 输入为启动进程环境中的 `MENDTRACE_HOME`，输出为 `pathlib.Path`。没有覆盖值时返回 `Path.home() / ".mendtrace"`。Session、权限、检查点、Hooks、MCP、定价和输入历史使用这一位置，不读取旧 CoreCoder 状态。

各模块常量在 import 时求值，因此覆盖值必须在进程启动前配置；后续加载 `.env` 不会迁移已导入模块的路径。这一限制明确写在环境示例和 README 中。环境变量、`Path`、模块导入时序是本改动需要掌握的 Python 知识。

例如设置 `MENDTRACE_HOME` 为一个可信临时目录后，Session 仍写 JSON，但位置变为该目录下 `sessions/`；不会复制旧 Session 或审批记录。输入历史写 `history`，与原用户历史分离。

## chat 配置兼容

`Config.from_env()` 继续服务通用 chat。局部 `setting` 按新变量、旧变量、提供商变量、默认值取首个非空值。外层 CLI 参数仍优先于 Config。数值沿用 `int`/`float` 转换，fallback 模型继续解析为 tuple。新旧变量同时存在时新值胜出；回归测试只使用合成值，不加载实际密钥。

这是品牌兼容迁移，不是 F004 的安全策略或 F006 的可信配置/预算系统。受控模式不搜索目标 `.env` 的要求仍由后续功能实现。

## 测试与验证

`tests/conftest.py` 在导入产品前隔离 HOME/USERPROFILE 和模型变量，autouse fixture 禁止测试加载私人 dotenv。`scripts/verify.py` 在子进程启动前进一步隔离临时目录、配置和 PATH，逐项保存命令、退出码、耗时与日志；它是测试工具，不是代码安全沙箱。

保留上游断言，新加六个品牌迁移用例。原 README 行数断言迁到 `code_metrics.md`；文档行号检查改为当前维护文档；版本一致性检查由测试文件位置定位 pyproject，不再依赖 cwd。源码变化后运行 `python scripts/update_code_metrics.py`，不能删掉有效统计断言。

测试与真实 Agent 效果分开：脚本模型证明控制链路，生成的测试需实际执行；Demo 的固定成功文案不能替代 Shell 结果。当前测试没有证明新增任务隔离、修复率、真实模型质量或付费提供商兼容性。

## 断点与手动体验

按 workflow.md 选择项目解释器，先运行 CLI help，再运行 Offline demo。断点放 `cli.main`、`Config.from_env`、`Agent.chat`、`Agent._exec_tool` 和 `ReadFileTool.execute`，观察参数、消息列表和工具结果；不要展开或分享真实配置中的 api_key。

下一步业务模块为 F001：结构化工具结果与参数校验，必须另外确认开发任务。没有为它创建 runtime/ 空框架、依赖或实现。
