# Evaluation

MendTrace implements frozen synthetic task admission, scripted repair runs, evidence-based summary and single-enhancement comparisons. The dataset and its license ship in [mendtrace/evaluation/data](../mendtrace/evaluation/data/).

See [evaluation guide](../docs/evaluation.md) for the Python admission API, exact CLI commands, output interpretation and metrics. Admission and repair execution require a trusted Docker Linux image. `mendtrace eval run --model scripted` uses known answers and is not a live-model benchmark; the CLI currently has no API model mode. No real-provider repair-rate claim is published here.
