# 合成评测参考

MendTrace 的评测由两步组成。先用标准补丁为合成题建立准入证据，再在固定的题目集合上运行并汇总候选修复。CLI 当前使用已知答案的 `scripted` 模式，适合验证流程与证据。想直接动手请看[单题操作和 Skills 对照](usage.md#8-离线评测)。

## 数据与准入

内置数据有四个开发题和四个评估题，每题包括输入源码、问题、固定测试和标准修复。数据和许可随软件分发。[内置数据集](../mendtrace/evaluation/data/) · [数据许可](../mendtrace/evaluation/data/LICENSE.txt)

Python 接口 `admit_tasks(output, image_id, cli, case_ids=...)` 需要全新输出目录和实际不可变镜像 ID。对每个题目，先用固定测试复现基线失败，再应用标准补丁并用独立环境重验。生成目录内的 `admission.json` 包含冻结的镜像、题目 ID、来源提交、准入判断和相关证据。命令的 `--admission` 参数填写这个 JSON **文件**。失败题可查看准入记录和单题报告。

## 运行与比较

| 操作 | 输入与输出 |
| --- | --- |
| `mendtrace eval run --admission FILE --output DIR --model scripted` | 使用准入 JSON 和新运行目录。可重复传 `--case` 选择子集。 |
| `mendtrace eval summary DIR` | 读取一个已有运行目录，核对原始结果和报告证据，重算指标。 |
| `mendtrace eval compare BASELINE ENHANCED` | 读取两个已有目录。基线无增强，对照可用 `--skill qualified-name@hash --skill-user-root ROOT` 只改变 Skills。版本、镜像、输入题目及顺序必须一致。 |

评测记录逐题的结果和证据。CLI 的 `run` 或 `summary` 在全部选中题目均验证成功时返回 0，存在未验证题目时返回 1，输入或证据不可用时返回 2。`compare` 重新核对两次运行的输入和证据后打印差异。

## 读懂指标

- `denominator` 是运行开始时选定的题目数，`verified` 是满足验收的数量。`verified_rate` 为两者之比。
- `states` 区分验证失败、停止、取消、不可确认及未运行等结果。缺少结果也保留在分母中。
- `failure_categories` 给出按失败原因归类的计数。遇到失败先检查该题的报告和事件。
- 请求数、动作数、用量、耗时和可用的费用字段都来自记录。未知值可保留为 `null`。
- `real_model_effect_measured: false` 表示本次没有测量真实模型修复效果。公开题包含标准答案，适合验证协议与报告一致性。

需要验证 Docker 执行和评测的实现时，使用[贡献指南](../CONTRIBUTING.md)中的开发验证入口。
