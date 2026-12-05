# Contributing

Start with [the architecture](docs/architecture.md), [the plan](PLANS.md) and the relevant [feature specification](docs/development/task_index.md). Preserve upstream MIT notices and distinguish inherited behavior from new work.

Work on develop or a focused branch, preserve existing local changes, and use a repository-local execution lock when concurrent maintenance is possible. Do not include private credentials, sessions, raw logs, personal learning/job records or assistant delegation settings in commits or distributions. Product prompts, native Skills, meaningful tests and fixtures remain public project resources.

For runtime changes run targeted tests, full offline regression, Ruff, dependency checks and the complete mypy check. Changes touching isolation or verification also require the designated Docker suite with an immutable freshly built image. Check both sdist/wheel contents and an independent wheel installation. [The maintainer workflow](docs/development/workflow.md) gives commands and result interpretation.

Submit a PR that explains behavior, compatibility, actual validation and remaining limitations. Wait for checks on the exact final commit and satisfy repository review/branch rules before merging. Never force push, rewrite remote history, weaken assertions to obtain a pass, or change visibility/protections as a shortcut.

Use normal engineering language. Record reproducible test summaries publicly, retain raw evidence privately, and keep real-model acceptance separate from scripted tests. Do not claim a user completed a manual exercise or understands an implementation without evidence.
