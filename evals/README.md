# Agent evaluation conventions — no results yet

Software tests verify deterministic contracts with pytest/Fakes; Agent evaluations measure implemented task behavior on frozen inputs under fixed model, tool policy, version, runner and budget. Neither implies the other.

F009 owns the future dataset/runner. Record dataset provenance/license/hash, baseline SHA, model/provider, prompts/Skills, tool configuration, trial count, budget, actual usage, elapsed time, authoritative verifier outcome and failure class. Keep denominators fixed; report unknowns as unknown. Separate scripted vs real models and synthetic vs real repositories. Compare P1 extensions only after a fixed baseline exists.

Potential metrics: task completion, tool correctness, repair and test success, policy interception, usage/cost, elapsed time, context behavior and recovery. Do not publish a metric before its mechanism and evidence exist. G0 has no repair benchmark, dataset or evaluation scores. Raw outputs belong in .local/, only reviewed sanitized summaries may become public.
