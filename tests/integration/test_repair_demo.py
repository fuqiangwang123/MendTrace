"""CLI synthetic repair is real Docker protocol evidence, never model effectiveness."""
import json

from mendtrace.cli import main


def test_real_scripted_repair_demo_has_independent_report(tmp_path, docker_cli, docker_image, capsys):
    root = tmp_path / 'demo'
    result = main(['demo', 'repair', '--case', 'SYN-D01', '--scripted', '--image-id', docker_image,
                   '--output', str(root), '--docker-executable', str(docker_cli.executable), '--docker-endpoint', docker_cli.endpoint])
    data = json.loads(capsys.readouterr().out)
    assert result == 0 and data['state'] == 'verified' and data['verdict'] == 'verified'
    assert data['real_model_effect_measured'] is False
    assert (root / 'report/manifest.json').is_file() and (root / 'report/patch.diff').is_file()
    assert (root / 'source/src/app.py').read_bytes() == b'def add(a, b):\n    return a - b\n'
