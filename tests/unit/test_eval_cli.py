"""Command routing and safe exits; software tests do not measure repairs."""
import json

import pytest

from mendtrace import cli
from mendtrace.evaluation import cli as eval_cli
from mendtrace.evaluation import runner
from tests.unit import test_eval_runner, test_eval_summary

evaluation = test_eval_runner.evaluation
completed = test_eval_summary.completed


def test_summary_public_route_recomputes_without_docker_or_model(completed, capsys, monkeypatch):
    from mendtrace.execution import doctor

    output, _ = completed
    monkeypatch.setattr(doctor, 'DockerCLI', lambda: pytest.fail('summary must not execute Docker'))
    with pytest.raises(SystemExit) as error:
        cli.main(['eval', 'summary', str(output)])
    assert error.value.code == 1
    result = json.loads(capsys.readouterr().out)
    assert result['metrics']['denominator'] == 3 and result['metrics']['verified'] == 0
    assert result['real_model_effect_measured'] is False


def test_summary_missing_evidence_safe_error_has_exit_two(tmp_path, capsys):
    with pytest.raises(SystemExit) as error:
        eval_cli.main(['summary', str(tmp_path / 'private-input-location')])
    assert error.value.code == 2
    output = capsys.readouterr().out
    assert json.loads(output)['reason'] == 'evaluation_inputs_or_evidence_unavailable'
    assert 'private-input-location' not in output


def test_no_cli_paid_model_path_exists(monkeypatch):
    monkeypatch.setattr(runner, 'EvaluationRunner', lambda *a, **k: pytest.fail('must reject before setup'))
    with pytest.raises(SystemExit) as error:
        eval_cli.main(['run', '--admission', 'frozen.json', '--output', 'new-output', '--model', 'api'])
    assert error.value.code == 2


def test_scripted_case_selection_and_complete_success_exit(monkeypatch, capsys):
    from mendtrace.execution import doctor

    calls = []
    monkeypatch.setattr(doctor, 'DockerCLI', lambda: 'read-only-cli')

    class Engine:
        def __init__(self, admission, docker):
            calls.append((str(admission), docker))

        def run(self, output, **kwargs):
            calls.append((str(output), kwargs))
            return {'metrics': {'denominator': 1, 'verified': 1}}

    monkeypatch.setattr(runner, 'EvaluationRunner', Engine)
    result = eval_cli.main(['run', '--admission', 'frozen.json', '--output', 'new-output', '--case', 'SYN-D01'])
    assert result is None  # __main__ passes this value to sys.exit.
    assert calls == [('frozen.json', 'read-only-cli'), ('new-output', {'case_ids': ['SYN-D01']})]
    assert json.loads(capsys.readouterr().out)['metrics']['denominator'] == 1


def test_python_module_entry_does_not_dump_return_objects(completed):
    import subprocess
    import sys

    output, _ = completed
    result = subprocess.run([sys.executable, '-m', 'mendtrace', 'eval', 'summary', str(output)],
                            capture_output=True, text=True, encoding='utf-8', timeout=30, check=False)
    assert result.returncode == 1  # blocked trials are an unsuccessful evaluation
    assert json.loads(result.stdout)['metrics']['denominator'] == 3
    assert result.stderr == ''


def test_explicit_pinned_guidance_is_passed_as_single_enhancement(monkeypatch, tmp_path, capsys):
    from mendtrace.execution import doctor
    from mendtrace.tasks.spec import digest
    from tests.unit.test_skill_discovery import make_skill

    path = make_skill(tmp_path / 'registered')
    raw_hash = digest(path.read_bytes())
    captured = []
    monkeypatch.setattr(doctor, 'DockerCLI', lambda: 'fake-docker-no-execution')

    class Engine:
        def __init__(self, *args):
            pass

        def run(self, output, **kwargs):
            captured.append(kwargs)
            return {'metrics': {'denominator': 1, 'verified': 1}}

    monkeypatch.setattr(runner, 'EvaluationRunner', Engine)
    eval_cli.main(['run', '--admission', 'frozen.json', '--output', 'new', '--skill-user-root', str(path.parent.parent),
                   '--skill', 'user:diagnose@' + raw_hash])
    assert captured[0]['enhancement'] == 'skills'
    provider = captured[0]['context_factory']
    assert provider.selected[0].content_hash == raw_hash and len(provider.frozen_refs) == 1
    assert json.loads(capsys.readouterr().out)['metrics']['verified'] == 1


def test_registered_root_without_selection_cannot_start_evaluation(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(runner, 'EvaluationRunner', lambda *a, **k: pytest.fail('do not prepare trials'))
    with pytest.raises(SystemExit) as error:
        eval_cli.main(['run', '--admission', 'frozen.json', '--output', 'new', '--skill-user-root', str(tmp_path)])
    assert error.value.code == 2
    assert json.loads(capsys.readouterr().out)['error'] == 'ValueError'
