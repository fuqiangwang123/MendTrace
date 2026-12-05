# Product scope and maintenance roadmap

MendTrace is a CLI for fixed-version Python repository diagnosis, controlled edits and independent verification. It retains the CoreCoder synchronous Agent, model/context/tool kernel under its original MIT attribution; the controlled repair layer adds explicit task scope, persistent facts, Docker execution and independent evidence.

## Supported feature contracts

- [F001 — structured-tool-results](docs/specs/F001-structured-tool-results.md)
- [F002 — task-git-workspace](docs/specs/F002-task-git-workspace.md)
- [F003 — task-state-recovery](docs/specs/F003-task-state-recovery.md)
- [F004 — tool-policy-approval](docs/specs/F004-tool-policy-approval.md)
- [F005 — events-artifacts-reports](docs/specs/F005-events-artifacts-reports.md)
- [F006 — context-budget-model](docs/specs/F006-context-budget-model.md)
- [F007 — docker-execution](docs/specs/F007-docker-execution.md)
- [F008 — repair-independent-verification](docs/specs/F008-repair-independent-verification.md)
- [F009 — evaluation-failure-analysis](docs/specs/F009-evaluation-failure-analysis.md)
- [F010 — native-skills](docs/specs/F010-native-skills.md)
- [F011 — python-repomap](docs/specs/F011-python-repomap.md)
- [F012 — confirmed-memory](docs/specs/F012-confirmed-memory.md)

The twelve contracts and 38 direct dependencies remain in docs/development/feature_dependencies.md. The 74-task technical traceability record remains in docs/development/task_index.md. Preserve these interfaces and acceptance conditions during maintenance.

## Boundaries

General chat uses trusted host tools and is distinct from controlled task execution. Controlled tasks require fixed commits, trusted execution/verification profiles, explicit write intentions and actual Docker. Skills, static RepoMap and manually confirmed Memory are optional guidance, never authority. The evaluation CLI supports scripted synthetic cases; live-model performance is unmeasured.

A web UI, distributed multi-user service, default MCP/hooks/subagents in repair mode, automatic target-repository commit/push/deploy and vector retrieval are outside the baseline. Adding them requires a separate design and evidence.

Priorities: reproducible installation, truthful evidence, safe recovery and stable interfaces before new functionality. No fixed fee, throughput or production availability guarantee is offered.
