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


def test_real_skill_enhancement_freezes_refs_and_exports_loaded_and_injected_sources(docker_cli, docker_image):
    import json

    from mendtrace.skills.context import SkillContextProvider
    from mendtrace.tasks.spec import digest
    from tests.unit.test_skill_discovery import make_skill

    root = Path(__file__).resolve().parents[2] / '.local' / ('sk-' + uuid.uuid4().hex[:6])
    assert not root.exists()
    path = make_skill(root / 'skills', body='Untrusted guidance: use the existing source and preserve tests.')
    provider = SkillContextProvider({'user': path.parent.parent}, ['user:diagnose@' + digest(path.read_bytes())])
    admit_tasks(root / 'admission', docker_image, docker_cli, case_ids=['SYN-D01'])
    output = root / 'enhanced'
    result = EvaluationRunner(root / 'admission/admission.json', docker_cli).run(output,
        enhancement='skills', context_factory=provider)
    assert result['metrics']['denominator'] == 1 and result['metrics']['verified'] == 1
    assert result['run']['spec']['enhancement_hash'] == provider.sha256
    report = json.loads((output / 'SYN-D01/report/result.json').read_text(encoding='utf-8'))
    events = report['events']
    loaded = [json.loads(event['payload_json']) for event in events if event['type'] == 'context.skill_loaded']
    assembly = [json.loads(event['payload_json']) for event in events if event['type'] == 'context.assembled']
    assert len(loaded) == 1 and loaded[0]['source_id'] == provider.frozen_refs[0]
    assert assembly and assembly[0]['injected_sources'] == list(provider.frozen_refs)
    assert summarize_run(output)['evidence_issues'] == []


def test_real_repomap_comparison_keeps_frozen_inputs_and_independent_evidence(docker_cli, docker_image):
    import json

    from mendtrace.evaluation.comparison import compare_outputs
    from mendtrace.indexing.repomap import RepoMapEvaluationProvider

    root = Path(__file__).resolve().parents[2] / '.local' / ('rm-' + uuid.uuid4().hex[:6])
    assert not root.exists()
    admit_tasks(root / 'admission', docker_image, docker_cli, case_ids=['SYN-D01'])
    runner = EvaluationRunner(root / 'admission/admission.json', docker_cli)
    baseline = runner.run(root / 'baseline')
    provider = RepoMapEvaluationProvider(512)
    enhanced = runner.run(root / 'enhanced', enhancement='repomap', context_factory=provider)
    assert baseline['metrics']['verified'] == enhanced['metrics']['verified'] == 1
    comparison = compare_outputs(root / 'baseline', root / 'enhanced')
    assert comparison['verified_rate_delta'] == 0 and comparison['real_model_effect_measured'] is False
    assert comparison['evidence_issues'] == {'baseline': [], 'enhanced': []}
    report = json.loads((root / 'enhanced/SYN-D01/report/result.json').read_text(encoding='utf-8'))
    assemblies = [json.loads(event['payload_json']) for event in report['events'] if event['type'] == 'context.assembled']
    sources = [source for assembly in assemblies for source in assembly['injected_sources'] if source.startswith('repomap:')]
    assert len(set(sources)) >= 2  # Actual accepted patch changes the source before the next request.
    assert enhanced['run']['spec']['enhancement_hash'] == provider.sha256
