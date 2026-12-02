"""One real Docker evaluation smoke; isolated from the eight-case score denominator."""
import uuid
from pathlib import Path

from mendtrace.evaluation.admission import admit_tasks
from mendtrace.evaluation.runner import EvaluationRunner, summarize_run


def test_real_scripted_evaluation_smoke_and_missing_report_never_scores(docker_cli, docker_image):
    root = Path(__file__).resolve().parents[2] / '.local' / ('es-' + uuid.uuid4().hex[:6])
    assert not root.exists()
    admission = root / 'admission'
    admit_tasks(admission, docker_image, docker_cli, case_ids=['SYN-D01'])
    output = root / 'trial'
    value = EvaluationRunner(admission / 'admission.json', docker_cli).run(output)
    assert value['metrics']['denominator'] == 1 and value['metrics']['verified'] == 1
    assert value['run']['model_script_contains_known_answer'] is True
    assert value['run']['real_model_effect_measured'] is False
    assert value['metrics']['prompt_tokens'] is None and value['metrics']['cost_usd'] is None
    recomputed = summarize_run(output)
    assert recomputed['metrics'] == value['metrics'] and recomputed['evidence_issues'] == []
    (output / 'SYN-D01/report/patch.diff').write_bytes(b'corrupted independent patch evidence')
    damaged = summarize_run(output)
    assert damaged['metrics']['verified'] == 0 and damaged['metrics']['denominator'] == 1
    assert damaged['metrics']['states']['unknown'] == 1
    assert damaged['evidence_issues'] == ['SYN-D01']
