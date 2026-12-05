# Limitations and resolved issues

Resolved in this baseline: full-package type-check failures; parent/HTTP MCP notification signature mismatch; ambiguous byte/text variables and optional-resource contracts. Packaging and engineering inventory now reject assistant delegation/config directories. Evaluation Docker fixtures use the selected temporary root so a deep source checkout does not defeat a short --basetemp.

The first remote typing job exposed an incomplete optional dependency declaration: full-package analysis follows the trusted verification runner's pytest import, but the typing extra omitted pytest. The extra now declares it explicitly; no missing-import ignore or source exclusion is used. Final-head CI must verify the corrected environment.

One PR Docker run did not observe OOMKilled in the old single-zero-allocation probe (92 passed, 1 failed), while the same source's develop run passed all 93. The test now writes nonzero bytes to every page of bounded retained buffers, still under the original 64 MiB container cap. It retains the strict OOM/error/blocked/cleanup assertions and adds inspection diagnostics; five local repetitions passed. This strengthens the fault injection rather than accepting a generic failure as OOM. The original failure does not establish a particular kernel/daemon root cause; final-head CI remains required.

Non-blocking limits: real-model compatibility/quality remains unmeasured; arbitrary real repositories require explicit trusted setup; ordinary chat runs host tools; static Python references are not a full call graph; finite synthetic stress does not establish production capacity. Deep Windows Docker host paths still require a short managed/temp root; global system settings are not changed.

Historical commits retain previous maintenance/delegation materials. Current-tree removal is not history erasure. No credentials were detected by the recorded scans, which do not guarantee all possible secrets are detectable. If a real leaked credential is later found, revoke it independently of file deletion.

All correctness, isolation, trustworthy evidence and required CI failures must be resolved before merge. Track exact final results in [verification](TEST_VERIFICATION.md); never reclassify infrastructure failures as successful repairs.
