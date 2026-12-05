"""Two independent processes must not mix repair evidence or retain owned containers."""
import concurrent.futures
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path


def test_parallel_scripted_repairs_keep_sources_evidence_and_resources_separate(tmp_path, docker_cli, docker_image):
    project = Path(__file__).resolve().parents[2]
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("MENDTRACE_", "CORECODER_", "OPENAI_", "DEEPSEEK_"))}
    env['PYTHONUTF8'] = '1'

    def repair(number):
        root = tmp_path / f'repair-{number}'
        command = [sys.executable, '-m', 'mendtrace', 'demo', 'repair', '--scripted', '--image-id', docker_image,
                   '--output', str(root), '--docker-executable', str(docker_cli.executable),
                   '--docker-endpoint', docker_cli.endpoint]
        completed = subprocess.run(command, check=False, cwd=project, env=env, capture_output=True, text=True,
                                   encoding='utf-8', errors='replace', timeout=360)
        assert completed.returncode == 0, completed.stdout + completed.stderr
        result = json.loads(completed.stdout)
        assert result['state'] == result['verdict'] == 'verified'
        assert result['real_model_effect_measured'] is False
        assert Path(result['report']) == root / 'report'
        assert (root / 'source/src/app.py').read_bytes() == b'def add(a, b):\n    return a - b\n'
        assert (root / 'report/patch.diff').is_file()
        with sqlite3.connect(root / 'facts.sqlite') as connection:
            task_ids = {row[0] for row in connection.execute('SELECT id FROM tasks')}
            assert len(task_ids) == 1
            task_id = next(iter(task_ids))
            for table in ('events', 'actions', 'execution_resources', 'artifacts'):
                assert {row[0] for row in connection.execute(f'SELECT DISTINCT task_id FROM {table}')} == task_ids
            resources = connection.execute('SELECT state FROM execution_resources').fetchall()
            assert resources and all(state == 'removed' for (state,) in resources)
        remaining = docker_cli.metadata(['ps', '-a', '--filter', 'label=io.mendtrace.task=' + task_id, '--format', '{{.ID}}'])
        assert not remaining.strip()
        return task_id

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        task_ids = list(pool.map(repair, range(2)))
    assert len(set(task_ids)) == 2
