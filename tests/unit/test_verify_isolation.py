"""Verify the runner isolates subprocess state without deleting existing user data."""
import json
import os
from pathlib import Path
from types import SimpleNamespace

from scripts import verify


def test_short_temp_is_fresh_owned_and_does_not_reuse_or_delete_user_paths(tmp_path, monkeypatch):
    monkeypatch.setattr(verify, '__file__', str(tmp_path / 'scripts/verify.py'))
    monkeypatch.setattr(verify.sys, 'argv', ['verify.py', '--short-temp'])
    monkeypatch.setenv('MENDTRACE_API_KEY', 'fake-private-key-fixture')
    monkeypatch.setenv('PYTEST_ADDOPTS', '--ignore=tests')
    existing = tmp_path / 'existing-private-temp'
    existing.mkdir()
    marker = existing / 'marker'
    marker.write_bytes(b'preserve')
    monkeypatch.setenv('TEMP', str(existing))
    calls = []

    def capture(command, **kwargs):
        calls.append((command, kwargs))
        return SimpleNamespace(returncode=0, stdout='', stderr='')

    monkeypatch.setattr(verify.subprocess, 'run', capture)
    assert verify.main() == 0
    roots = [Path(call[1]['env']['TEMP']) for call in calls]
    assert len(set(roots)) == 1 and roots[0] != existing and roots[0].is_dir()
    assert roots[0].name.startswith('mt-v-')
    assert marker.read_bytes() == b'preserve'
    assert 'MENDTRACE_API_KEY' in os.environ and os.environ['TEMP'] == str(existing)
    for _, options in calls:
        assert 'MENDTRACE_API_KEY' not in options['env'] and 'PYTEST_ADDOPTS' not in options['env']
    pytest_command = calls[1][0]
    assert pytest_command[2:5] == ['pytest', 'tests', '-q']
    assert '--basetemp=' + str(roots[0] / 'pytest') in pytest_command
    receipt = list((tmp_path / '.local/verification').glob('*/environment.json'))
    assert len(receipt) == 1 and json.loads(receipt[0].read_text())['short_temp'] is True
