# 评测与结果解释

内置冻结数据在 [evaluation/data](../mendtrace/evaluation/data/)，共四个 development 与四个 evaluation 合成 Python 算术任务，另有故障夹具。数据带版本、内容哈希和[许可](../mendtrace/evaluation/data/LICENSE.txt)；包含标准补丁，不能当秘密盲测。软件单元测试、scripted 合成工程链和真实模型评测分别解释。

## 准入和运行

先构建可信执行镜像，使用实际不可变 image_id。标准补丁准入在新合成仓库复现冻结基线失败，再验证标准补丁和导出证据；不调用模型。该步骤是 Python API，当前没有 eval admit CLI：

```python
from pathlib import Path
from mendtrace.evaluation.admission import admit_tasks
from mendtrace.execution.doctor import DockerCLI
admit_tasks(Path(".local/admission-new"), "sha256:<实际镜像ID>", DockerCLI())
```

输出目录必须全新。随后使用准入目录运行：

```powershell
mendtrace eval run --admission .local/admission-new --output .local/eval-new --model scripted
mendtrace eval summary .local/eval-new
mendtrace eval compare <baseline目录> <enhanced目录>
```

run 当前仅提供 scripted 模型，使用已知答案验证修复、策略与证据协议；没有真实模型 eval CLI 模式。`task run --allow-api` 是另一条明确授权的产品入口，不能把其存在描述为已经完成真实模型评测。真实模型评测需固定服务/模型/价格/预算/数据准入并单独授权费用。

运行绑定 admission、dataset、镜像、case 子集及上下文增强。Skills 对照可显式 --skill qualified-name@hash 并登记根；compare 要求冻结输入一致，只改变单一增强。目录中保留逐 case 结果、报告及汇总；缺失/变造证据会拒绝汇总。

## 指标

[metrics.py](../mendtrace/evaluation/metrics.py) 从原始记录重算固定 denominator；缺失任务计 not_run。verified_rate = verified / 冻结任务数；failed、blocked、stopped、cancelled、unknown 不事后剔除。失败分类包括权限、预算、资产完整性、证据/协议、环境与修复失败。另记录 requests、actions、tool_failures、Token、cost_usd、elapsed_seconds；存在未知值的聚合保持 null。

测试通过不证明真实服务有效率、真实仓库适用性或生产可靠性。标准答案 scripted 通过率仅是协议验证，不能报告为模型成绩。真实原始运行数据及凭据不随源码或发行包发布。

## 开发者复现

```powershell
python -m pytest tests/unit -q
python -m pytest tests/integration/test_eval_admission.py tests/integration/test_eval_docker_smoke.py -q --require-docker --docker-endpoint <endpoint> --docker-image-id <实际image_id>
```

Docker 不可用的执行结果应明确标为阻塞，不能写成通过。离线指标与拒绝用例不需要付费模型。[贡献检查](../CONTRIBUTING.md)。
