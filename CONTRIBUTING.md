# Contributing

Use Python >=3.10, Git and an isolated virtual environment. Windows Shell tests require Git Bash. Install from the repository root:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev,typing]" build twine
```

On Linux/macOS use `.venv/bin/python`. Work on a feature branch based on develop; submit reviewable changes, preserving unrelated edits and upstream attribution. main is the stable integration branch; required review and CI rules apply.

The synchronous `agent.py`, model adapters, context and tools form the chat kernel. `tasks/`, `runtime/`, `policy/`, `repository/` and `storage/` implement controlled orchestration. `execution/` hosts the Docker protocol; `verification/` independently judges candidates; `evidence/` exports results. Skills, indexing and Memory provide bounded contextual input. See [architecture](docs/architecture.md).

Use explicit names, type annotations and bounded operations. Follow Ruff and existing interfaces. Product changes need meaningful positive/negative tests; offline tests must use fixtures and deterministic models. Never weaken assertions to hide environment failures.

```powershell
python scripts/verify.py --demo --short-temp
python -m mypy --follow-untyped-imports mendtrace
python -m build
python -m twine check dist/*
python scripts/check_distribution.py
python scripts/check_engineering.py
```

verify runs pytest, Ruff, compileall, pip check and public boundary/link checks, with private HOME/TEMP and model environment isolation. Default pytest excludes opt-in live API tests. Use actual results from the current commit; scripted tests do not establish live-model quality.

For Docker/executor/verification changes, build with `python scripts/build_executor.py --result-file .local/executor.json`, then run designated integration tests with `--require-docker --docker-endpoint <endpoint> --docker-image-id <actual immutable ID>`. Missing Docker is a blocker for these checks, not a pass. Do not enable host fallback. CI contains the authoritative integration test list.

Before committing: inspect `git status`, exact unstaged/staged diffs and `git diff --check`; run relevant checks and inspect both distributions. Do not commit credentials, private runtime data, machine settings or generated reports. Boundary checks inspect the tracked index, including staged additions; .gitignore alone does not untrack files. Never change author identity or rewrite remote history as routine cleanup.

Report defects through repository Issues with version, platform, minimal reproduction, expected/actual behavior and sanitized errors. Do not attach credentials, private source or raw sessions. Preserve MIT and third-party notices; copying additional code requires license review. [Security boundaries](docs/security.md).
