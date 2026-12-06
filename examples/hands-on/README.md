# 受控修复练习

`lab.py` 为练习生成小型 Python Git 仓库、任务说明、验证配置、SQLite 状态、精确审批文件和脚本模型响应。`init` 建立一次练习，`task` 在同一套练习资料下登记新任务，`inspect` 读取指定任务与记录的数量。

从已激活的虚拟环境进入 MendTrace 源码根目录。先按[手册第 5 节](../../docs/usage.md#5-第一次受控修复)准备 Docker 和实际镜像 ID，再按[手册第 6 节](../../docs/usage.md#6-准备和管理受控任务)逐步初始化、检查、执行并读取报告。

```powershell
python examples/hands-on/lab.py --help
python examples/hands-on/lab.py init --help
python examples/hands-on/lab.py task --help
python examples/hands-on/lab.py inspect --help
```

`init --multi` 增加第二个算术缺陷。新任务的输出和 `selection.json` 给出实际 `task_id`、`checkout` 与 `control`。想体验固定版本的 Skills 或 Memory，见[手册第 7 节](../../docs/usage.md#7-索引skillsmemory-和-mcp)。执行结果及数据库留在本地练习目录，下一次可选择新的输出路径继续。
