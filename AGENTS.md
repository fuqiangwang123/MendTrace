# Contributor and coding-agent guidance

Read README, CONTRIBUTING, PLANS, PROGRESS, the feature specifications and relevant tests before changes. Preserve the synchronous Agent/model/context/tool boundaries and upstream MIT attribution.

Use explicit names and bounded, maintainable implementations. Preserve unrelated working changes. Use isolated fixtures for file/process/Git tests. Do not expose credentials, sessions, databases, raw logs or personal records in commits or packages. Product prompts, tool descriptions, example product Skills and synthetic fixtures are required runtime/test content and remain public.

Run the affected tests, full offline regression where appropriate, Ruff, mypy, packaging and designated Docker checks. Keep meaningful assertions and report failures/skips honestly. Mock/scripted results do not establish live-model effectiveness. Controlled task execution must not fall back to host execution; knowledge cannot grant permissions.

For concurrent maintenance in one checkout, use scripts/development_guard.py and private .local checkpoints. Review the exact diff and public/distribution boundaries before ordinary commits. Do not force push or rewrite history. Merge only after required checks and repository review rules pass. No release, deployment or external paid request follows automatically from a merge.
