"""Actual CLI run uses the same controller and real Linux Docker evidence."""
import json
from dataclasses import asdict

from mendtrace.execution.profiles import ExecutionProfile
from mendtrace.tasks.run_cli import main
from mendtrace.tasks.spec import digest
from tests.integration.test_verification_baseline import frozen_profile


def test_real_offline_cli_returns_verified_report_without_api(repair_input, tmp_path, docker_cli, docker_image, capsys):
    _, spec, handle, store, lease, tests = repair_input
    store.release_lease(lease)
    execution = ExecutionProfile('exec', docker_image)
    verification = frozen_profile(docker_image, tests)
    catalog, profile, script, approvals = [tmp_path / name for name in ('profiles.json', 'verification.json', 'script.json', 'approvals.json')]
    catalog.write_text(json.dumps({'execution': {'exec': asdict(execution)}, 'verification': {'verify': asdict(verification.execution)}}))
    profile.write_text(verification.json)
    content = 'def add(a, b):\n    return a + b\n'
    script.write_text(json.dumps({'responses': [{'tool_calls': [{'id': 'write', 'name': 'write_file',
                                                                'arguments': {'file_path': 'src/app.py', 'content': content}}]},
                                             {'content': 'candidate'}]}))
    approvals.write_text(json.dumps([[{'tool_name': 'write_file', 'arguments': {'file_path': 'src/app.py', 'content': content},
                                       'expected_before_sha256': digest(b'def add(a, b):\n    return a - b\n')}]]))
    result = main(['--task-id', spec.task_id, '--managed-root', str(handle.manager_root), '--database', str(store.database.path),
                   '--profiles', str(catalog), '--verification-profile', str(profile), '--script', str(script),
                   '--approval-plan', str(approvals), '--output', str(tmp_path / 'report'),
                   '--docker-executable', str(docker_cli.executable), '--docker-endpoint', docker_cli.endpoint])
    data = json.loads(capsys.readouterr().out)
    assert result == 0 and data['verdict'] == 'verified' and data['state'] == 'verified'
    assert data['budget']['requests'] == 2 and data['budget']['cost'] is None
