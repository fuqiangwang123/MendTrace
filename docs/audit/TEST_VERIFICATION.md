# Engineering verification

Verification date: 2026-12-05. Local control plane: Windows 11 build 26200, Python 3.11.1, AMD64, 12 logical CPUs; Docker Desktop Linux engine 29.10.1. No external model request, credential or paid API was used. Raw outputs and databases are private; publish only this summary.

## Local gates

- Final full offline suite: 1451 passed, 68 skipped, 1 deselected; 815.77 seconds pytest time. All six verify.py gates returned zero. Docker opt-in cases, including the new concurrent-repair case, and the Windows resource-module case are not covered by that offline pass.
- Ruff, compileall, pip check and offline demo succeeded. Complete `mypy --check-untyped-defs mendtrace`: no issues in 124 files, also reproduced in an independent dependency environment.
- Fault/validation/guard focus: 64 passed; final tool/MCP/HTTP compatibility focus: 194 passed; budget/context/fault focus: 35 passed. These overlap the full suite and must not be summed into a larger unique count.
- Built wheel and sdist passed Twine and private-entry inventory. Independent wheel installation checked CLI/task/Skills/session operations; installed resource tests: 43 passed, 1 platform skip, 1 pytest plugin-rewrite warning. The final installed wheel matched all 124 source files byte-for-byte; the installed resource check repeated successfully (43 passed, 1 skipped, 1 plugin warning).
- Required-Docker run: 87 passed and 5 evaluation failures in 715.09 seconds. The failed tests wrote fixtures beneath a deep checkout; runner evidence showed import/collection failure or missing verification evidence. Fixture roots now respect pytest's short temp root; original assertions and failure evidence remain. The corrected admission/evaluation suite subsequently passed all 16 cases in 181.11 seconds, including the five previous failures. Combined with the 87 unaffected passes and the new parallel-repair test, every designated local case has passed; final-head CI rebuilds the image and runs all 93 together before integration.
- Two independent Python processes completed real Docker scripted repairs concurrently: 1 test passed in 28.22 seconds. Both independently verified, retained unchanged sources, owned distinct task/event/artifact records, and left no containers with their task labels. This measures protocol isolation, not real-model effectiveness.
- Follow-up PR gate: one OOM injection did not observe OOMKilled, despite the same source's develop Docker gate passing 93 cases. A bounded page-writing probe replaced the single-zero-allocation probe; five local repetitions passed with all original OOM/error/blocked/cleanup assertions retained. No peak resident-memory metric or definitive daemon root cause is inferred from this test. Final-head CI must repeat the complete suite.

## Finite stability matrix

`scripts/check_stability.py` ran three successful rounds: 83.844/87.719/77.360 seconds. Each used the same fixed bounded load; all assertions passed.

| Scenario | Load and required observation |
|---|---|
| SQLite / task association | 4 writers × 100 short transactions; exactly 101 events per task including creation |
| Same-task contention | 8 simultaneous lease contenders; exactly 1 owner and 7 conflicts; release afterwards |
| Output and export | 1 MiB input, 64 KiB action cap, 1 KiB preview, 1600 extra events; incomplete output cannot produce verified |
| Memory lifecycle | 500 proposals, 250 synthetic confirmations, exact repo/commit filters, 50-result cap; 500 expire and are cleaned |
| Index and workspaces | 4 independent workspaces, 200 Python files × 10 functions; add/change/delete invalidation, untouched peer workspace, 3 maps capped at 256 estimated tokens |
| Resource distinction | Parent Python thread count returns 1→1 in each round; retained databases, patches and reports are intentional evidence |

Limits: 4 normal workers, 8 lease contenders, 900 seconds per stability round. Assertion/exception/deadline stops the run. Docker profiles use finite 1 CPU / 1 GiB / 128 PIDs / 120-second commands by default; two-process repair test has 360-second per-process timeout. The designated suite has the existing CI 25-minute job limit. No unbounded provider load or host fallback is allowed.

The 200-file workload is a synthetic index/cache exercise, not an industrial repository scalability claim. Peak RSS, OS handle counts, latency percentiles and sustained production throughput were **not measured**. Thread observations do not prove absence of all process/OS leaks. Docker cleanup is checked through exact owned task labels and persistent resource records; do not remove foreign resources or call retained evidence a leak.

## Fault and boundary evidence

Model tests inject 429/503, stream truncation/interruption, missing usage, wrong tool parameters, timeouts and cancellation. The actual OpenAI SDK contacts only a local HTTP fault service. SDK implicit retry/fallback is disabled in the single-attempt controlled adapter; retries, summaries and fallback share the ledger. Tests assert no provider attempt or write after stopped/cancelled limits.

See [model adapter tests](../../tests/unit/test_model_client.py), [retry tests](../../tests/unit/test_model_retry.py), [budget tests](../../tests/unit/test_budget.py), [fault integration](../../tests/integration/test_model_budget_faults.py), [parallel repair](../../tests/integration/test_parallel_repairs.py) and [Docker interruptions](../../tests/integration/test_repair_interruptions.py). Docker faults, resource ownership, baseline reproduction, patch reconstruction, frozen tests and evidence corruption are covered by the designated Docker suite, not by a model's final answer.

## Reproduction

From the source root with dev and typing dependencies installed, use `python scripts/verify.py --short-temp --demo` for isolated offline tests. Expected: zero exit; raw evidence path is printed. Inspect its per-command logs and skipped reasons on failure. Use `python -m mypy --check-untyped-defs mendtrace` separately; expected zero diagnostics, do not hide errors with global ignores.

For the bounded matrix run `python scripts/check_stability.py --output .local/stability-new-run` with a new output directory. It creates only synthetic repositories and private state; no Docker/API is required. Expected: six scenario records in summary.json and zero exit. Preserve a failed run and retry under a new name; never overwrite old evidence.

Docker reproduction uses the exact build and pytest list in [CI](../../.github/workflows/ci.yml), including `--require-docker` and the actual immutable image ID. On Windows choose a short, fresh `--basetemp` with an existing parent; Desktop bind mounts can fail at deep host paths. Never convert missing Docker or infrastructure errors into a host execution pass.

## Acceptance boundaries

These are automated/local-script engineering results. No manual L01–L12 completion or real-provider repair result is recorded. CI on the exact integration head and merged main remains a separate gate; consult [Actions](https://github.com/fuqiangwang123/MendTrace/actions) for actual remote status. No PyPI/server deployment, model repair-rate or production reliability claim follows.
