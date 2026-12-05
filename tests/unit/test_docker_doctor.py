"""Read-only Docker admission rejects remote engines and never installs or falls back."""
import json
import os
import subprocess
import sys
from types import SimpleNamespace

import pytest

from mendtrace.execution.doctor import DockerCLI, ExecutionUnavailable, doctor, local_endpoint, locate_docker


@pytest.fixture
def executable(tmp_path):
    path = tmp_path / ('docker.exe' if os.name == 'nt' else 'docker')
    path.write_bytes(b'fixture executable; never executed')
    path.chmod(0o755)
    return path


class MetadataRunner:
    def __init__(self, *, endpoint='unix:///var/run/docker.sock', system='linux', image_exists=True):
        self.endpoint, self.system, self.image_exists = endpoint, system, image_exists
        self.calls = []
    def __call__(self, argv, **kwargs):
        self.calls.append((argv, kwargs))
        if argv[-2:] == ['context', 'show']:
            payload = b'desktop-linux\n'
        elif 'context' in argv and 'inspect' in argv:
            payload = json.dumps([{'Endpoints': {'docker': {'Host': self.endpoint}}}]).encode()
        elif 'version' in argv:
            payload = json.dumps({'Client': {'Version': 'fixture-client'}, 'Server': {'Version': 'fixture-server', 'Os': self.system}}).encode()
        elif 'image' in argv and 'inspect' in argv:
            if not self.image_exists:
                return SimpleNamespace(returncode=1, stdout=b'', stderr=b'fixture missing image')
            payload = json.dumps([{'Id': argv[-1], 'Os': 'linux'}]).encode()
        else:
            pytest.fail('doctor attempted a non-metadata operation')
        return SimpleNamespace(returncode=0, stdout=payload, stderr=b'')


def test_local_linux_admission_is_read_only_and_does_not_claim_isolation(executable, monkeypatch):
    monkeypatch.setenv('MENDTRACE_API_KEY', 'fixture-credential')
    monkeypatch.setenv('OPENAI_API_KEY', 'fixture-credential')
    runner = MetadataRunner()
    cli = DockerCLI(executable=executable, run=runner)
    result = doctor(cli=cli, image_id='sha256:' + 'a' * 64)
    assert result.available and result.server_os == 'linux' and result.image_present and not result.isolation_verified
    assert result.reason == 'engine_metadata_available_not_isolation_acceptance'
    for argv, kwargs in runner.calls:
        assert kwargs['stdin'] == subprocess.DEVNULL and kwargs.get('shell', False) is False
        assert 'OPENAI_API_KEY' not in kwargs['env'] and 'MENDTRACE_API_KEY' not in kwargs['env']
        assert not any(argument in {'pull', 'run', 'create', 'start', 'install'} for argument in argv[1:])
    assert runner.calls[-1][0][1:3] == ['--host', 'unix:///var/run/docker.sock']


@pytest.mark.parametrize('endpoint', ['tcp://127.0.0.1:2375', 'ssh://remote', 'https://remote', 'npipe:////remote/pipe/docker'])
def test_nonlocal_or_unsupported_context_is_blocked_before_engine_use(executable, endpoint):
    runner = MetadataRunner(endpoint=endpoint)
    with pytest.raises(ExecutionUnavailable, match='remote_or_unsupported'):
        DockerCLI(executable=executable, run=runner)
    assert len(runner.calls) == 2


def test_windows_engine_and_absent_pinned_image_do_not_fall_back(executable):
    windows = doctor(cli=DockerCLI(executable=executable, run=MetadataRunner(system='windows')))
    assert not windows.available and windows.reason == 'linux_docker_engine_required'
    absent = doctor(cli=DockerCLI(executable=executable, run=MetadataRunner(image_exists=False)), image_id='sha256:' + 'a' * 64)
    assert not absent.available and absent.image_present is False and absent.reason == 'pinned_local_image_unavailable'
    with pytest.raises(ValueError):
        doctor(image_id='python:latest')


def test_current_directory_is_not_implicitly_an_executable_search_path(executable, monkeypatch):
    monkeypatch.chdir(executable.parent)
    with pytest.raises(ExecutionUnavailable, match='missing'):
        locate_docker(search_path='')
    assert locate_docker(search_path=str(executable.parent)) == executable.resolve()
    with pytest.raises(ExecutionUnavailable, match='untrusted_workspace'):
        locate_docker(executable=executable, denied_roots=[executable.parent])


@pytest.mark.parametrize('endpoint,expected', [('unix:///var/run/docker.sock', True),
                                             ('npipe:////./pipe/dockerDesktopLinuxEngine', True),
                                             ('unix:///sock\nextra', False), ('npipe://host/pipe/x', False)])
def test_endpoint_syntax(endpoint, expected):
    assert local_endpoint(endpoint) is expected


def test_python_module_propagates_doctor_blocked_exit_code():
    env = {**os.environ, 'PATH': '', 'PYTHONIOENCODING': 'utf-8'}
    result = subprocess.run([sys.executable, '-m', 'mendtrace', 'doctor'], env=env, capture_output=True, timeout=20, check=False)
    assert result.returncode == 2
    assert json.loads(result.stdout)['reason'] == 'docker_executable_missing'
