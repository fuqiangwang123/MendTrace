"""The teaching helper must preserve existing work and freeze real task inputs."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location('hands_on_lab', Path(__file__).parents[1] / 'examples/hands-on/lab.py')
lab = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lab)


def test_existing_output_is_never_overwritten(tmp_path):
    sentinel = tmp_path / 'user.txt'
    sentinel.write_bytes(b'keep my work')
    with pytest.raises(FileExistsError):
        lab.init(tmp_path, 'sha256:' + 'a' * 64)
    assert sentinel.read_bytes() == b'keep my work'
    assert sorted(path.name for path in tmp_path.iterdir()) == ['user.txt']


@pytest.mark.parametrize('multi,expected_cases', [(False, 2), (True, 3)])
def test_fixture_freezes_tests_and_new_task_preserves_source(tmp_path, multi, expected_cases):
    result = lab.init(tmp_path / 'fresh', 'sha256:' + 'a' * 64, multi)
    root = Path(result['root'])
    before = {path.relative_to(root / 'source').as_posix(): path.read_bytes()
              for path in (root / 'source').rglob('*.py')}
    verification = json.loads((Path(result['control']) / 'verification.json').read_text(encoding='utf-8'))
    assert len(verification['case_ids']) == expected_cases
    baseline = subprocess.run([sys.executable, '-m', 'pytest', 'tests', '-q'], cwd=root / 'source',
                              capture_output=True, text=True, encoding='utf-8', errors='replace', check=False)
    assert baseline.returncode == 1
    assert '1 passed' in baseline.stdout
    assert f'{expected_cases - 1} failed' in baseline.stdout
    second = lab.new_task(root, skill=True)
    assert second['task_id'] != result['task_id']
    assert second['skill_selection'].startswith('user:diagnose@')
    task = json.loads((Path(second['control']) / 'task.json').read_text(encoding='utf-8'))
    assert task['skill_refs'] and task['protected_paths'] == ['tests']
    assert 'return a + b' not in task['issue_snapshot']
    assert before == {path.relative_to(root / 'source').as_posix(): path.read_bytes()
                      for path in (root / 'source').rglob('*.py')}
    lab.inspect(root, second['task_id'])
