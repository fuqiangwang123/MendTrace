# 人工体验资源

从 [中文用户指南](../../docs/user-guide/00-START-HERE.md) 开始。`lab.py` 仅离线创建合成Git仓库、冻结TaskSpec/Profile、SQLite和精确写入审批；不调用模型、不读模型配置、不删除旧文件。代码复用项目已有SYN-D01夹具，不新增评测平台。

在项目根使用 `.venv/Scripts/python.exe examples/hands-on/lab.py --help`；init必须指定新output与真实不可变image-id，--multi生成两个业务缺陷；task创建全新任务（可显式--skill或--memory-ref），inspect只读状态计数。完整可复制命令与预期结果见01/04。恢复始终换新目录init，旧证据保留。不要把生成的数据库、源Git、模型配置或原始日志提交。

单文件基线1 failed/1 passed，多文件2 failed/1 passed；正确补丁后分别2/3 passed。Script只证明协议链，不是模型能力。源码中的标准答案仅用于离线脚本与控制面精确审批，不注入真实模型任务正文；公开小题不声称秘密盲测。
