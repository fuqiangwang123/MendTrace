"""Actual CLI run uses the same controller and real Linux Docker evidence."""
import json
from dataclasses import asdict

import pytest

from mendtrace.execution.profiles import ExecutionProfile
from mendtrace.tasks.run_cli import main
from mendtrace.tasks.spec import digest
from tests.integration.test_verification_baseline import frozen_profile


@pytest.mark.parametrize('index_tools,repo_map_tokens', [(False, 0), (True, 0), (False, 512)])
def test_real_offline_cli_returns_verified_report_without_api(repair_input, tmp_path, docker_cli, docker_image, capsys, index_tools, repo_map_tokens):
    _, spec, handle, store, lease, tests = repair_input
    store.release_lease(lease)
    execution = ExecutionProfile('exec', docker_image)
    verification = frozen_profile(docker_image, tests)
    catalog, profile, script, approvals = [tmp_path / name for name in ('profiles.json', 'verification.json', 'script.json', 'approvals.json')]
    catalog.write_text(json.dumps({'execution': {'exec': asdict(execution)}, 'verification': {'verify': asdict(verification.execution)}}))
    profile.write_text(verification.json)
    content = 'def add(a, b):\n    return a + b\n'
    responses = [{'tool_calls': [{'id': 'write', 'name': 'write_file',
                                 'arguments': {'file_path': 'src/app.py', 'content': content}}]}, {'content': 'candidate'}]
    if index_tools:
        responses.insert(0, {'tool_calls': [{'id': 'lookup', 'name': 'index_symbols', 'arguments': {'query': 'add'}}]})
    script.write_text(json.dumps({'responses': responses}))
    approvals.write_text(json.dumps([[{'tool_name': 'write_file', 'arguments': {'file_path': 'src/app.py', 'content': content},
                                       'expected_before_sha256': digest(b'def add(a, b):\n    return a - b\n')}]]))
    result = main(['--task-id', spec.task_id, '--managed-root', str(handle.manager_root), '--database', str(store.database.path),
                   '--profiles', str(catalog), '--verification-profile', str(profile), '--script', str(script),
                   '--approval-plan', str(approvals), '--output', str(tmp_path / 'report'),
                   '--docker-executable', str(docker_cli.executable), '--docker-endpoint', docker_cli.endpoint,
                   '--repo-map-tokens', str(repo_map_tokens), *(['--index-tools'] if index_tools else [])])
    data = json.loads(capsys.readouterr().out)
    assert result == 0 and data['verdict'] == 'verified' and data['state'] == 'verified'
    assert data['budget']['requests'] == (3 if index_tools else 2) and data['budget']['cost'] is None
    if index_tools:
        lookup = next(row for row in store.actions(spec.task_id) if row['tool_call_id'] == 'lookup')
        result = json.loads(lookup['result_json'])
        assert result['status'] == 'ok' and json.loads(result['summary'])['hits'][0]['path'] == 'src/app.py'
        assert any(event['type'] == 'index.queried' for event in store.events.query(spec.task_id))
    if repo_map_tokens:
        assert any(event['type'] == 'context.assembled' and
                   any(source.startswith('repomap:') for source in event['payload']['injected_sources'])
                   for event in store.events.query(spec.task_id))
