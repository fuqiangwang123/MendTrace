# Offline controlled-task fixture

`lab.py` creates a new synthetic Git repository, TaskSpec, execution/verification Profiles, SQLite state, exact approval plan and known-answer script. It does not load model credentials or call a model. Generated state belongs in a private new directory.

Install MendTrace first, then from the repository root:

```powershell
python examples/hands-on/lab.py --help
python examples/hands-on/lab.py init --output <全新绝对目录> --image-id sha256:<实际镜像ID>
```

`init --multi` creates two business defects. The returned JSON and per-task selection.json contain task_id, control and checkout paths. Use those exact paths:

```powershell
mendtrace task run --task-id <task_id> --managed-root <root>/tasks --database <root>/facts.sqlite --profiles <root>/profiles.json --verification-profile <control>/verification.json --approval-plan <control>/approval.json --script <control>/script.json --output <全新报告目录>
python examples/hands-on/lab.py inspect --root <root> --task-id <task_id>
```

Preparation needs Git and an immutable image ID; execution requires the matching trusted Docker Linux image. Use `task --root <root> [--skill] [--memory-ref <固定引用>]` to create another task with explicit context selection; terminal tasks are not reopened. Keep old output and create a fresh directory for a new fixture.

The single-file baseline has one failing and one passing test; its standard patch should pass both. Multi-file baseline has two failing and one passing test; the standard patch should pass all three. Always inspect actual verifier evidence. These are known-answer synthetic protocol examples, not a real-model repair score. See [usage](../../docs/usage.md) and [evaluation](../../docs/evaluation.md).
