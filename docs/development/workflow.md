# Maintenance workflow

1. Inspect branch, remote, HEAD, dirty/untracked paths and active work before editing. Preserve unrelated changes; do not stage them implicitly.
2. Read the feature contract and actual implementation/tests. Save scoped decisions and reproduce defects before fixes.
3. Use the existing cooperative OS guard for a shared checkout: `python scripts/development_guard.py --run-id UNIQUE hold`. Keep it held through the maintenance run; use its checkpoint operation with private .local JSON. On completion send release. Never steal an uncertain lock or replay unknown external effects.
4. Run affected tests, Ruff and mypy. Expand to complete offline regression, bounded stability, real Docker isolation, package/distribution and installed-wheel checks for baseline changes. Keep raw logs/private state local and publish only necessary sanitized summaries.
5. Inspect exact staged content and new commits for secrets/private material. Build packages from the reviewed tree and inspect their contents independently.
6. Push develop normally. Submit a PR to main with problem, behavior, compatibility, actual validation and limits. Merge using repository-permitted methods only after the final SHA's required checks/reviews pass. Verify main and its CI afterwards.

No force push, history rewrite, protection bypass, visibility change or automatic model API request. Retain all licenses and distinguish inherited code from repository-specific changes.

The existing scripts/verify.py runs isolated deterministic checks; --short-temp reduces Windows path depth. The designated Docker options must use a real immutable worker image. Missing Docker is a failed/blocked designated gate, never a host fallback. Live-model tests are opt-in and excluded from normal validation.

Personal planning, assistant delegation prompts, raw evidence, model keys and employment/learning notes are local-only. Technical specifications, tests, runtime prompts and product Skills remain public.
