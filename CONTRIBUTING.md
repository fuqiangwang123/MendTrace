# Contributing

Read AGENTS.md, PROGRESS.md, PLANS.md and the relevant docs/specs/ file before editing. Keep changes scoped to an authorized feature. Major design changes need explicit agreement.

Use `develop` for approved daily and future automated development; keep `main` for accepted stable versions. Subtasks receive targeted tests, necessary integration checks, self-review, security checks and local Conventional Commits; full regression and push are not defaults. High-risk changes require expanded checks. Whole features require consolidated acceptance, full regression, applicable evaluation/SQLite/Docker validation, complete review and Chinese learning documentation before ordinary pushes to `fuqiangwang123/MendTrace` on `develop`. This Public repository is explicitly approved. Never force push, rewrite remote history, change visibility or automatically merge `main`. See docs/development/workflow.md for the complete gates and recovery protocol.

Run the offline validation in docs/development/workflow.md, retain meaningful assertions, and report exact results and limitations. Never submit secrets, real sessions, private notes, `.local/`, `.env` or a virtual environment. Real API evaluations require explicit scope and budget.

Attribute upstream work, preserve licenses and describe only changes actually implemented. Target architecture is not current behavior.
