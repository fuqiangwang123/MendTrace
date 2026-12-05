"""Real negative sandbox checks; these are opt-in, mandatory in Docker CI."""
from dataclasses import replace

from mendtrace.execution.profiles import RegisteredCommand
from mendtrace.runtime.contracts import ToolStatus
from tests.integration.test_docker_execution import approved, assert_removed, make_backend


def run_fixed(owned_workspace, tmp_path, docker_cli, docker_image, code, **limits):
    command = RegisteredCommand('probe', ('python', '-I', '-B', '-c', code))
    backend, dispatcher = make_backend(owned_workspace, tmp_path, docker_cli, docker_image, [command], timeout=30)
    backend.profile = replace(backend.profile, **limits)
    result = approved(dispatcher, 'run_command', {'command_id': 'probe'})
    assert_removed(backend)
    return backend, result


def test_real_network_readonly_credentials_and_effective_constraints(owned_workspace, tmp_path, docker_cli, docker_image, monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY', 'synthetic-do-not-inherit')
    code = """
import os,socket
from pathlib import Path
assert os.getuid()==1000
assert 'OPENAI_API_KEY' not in os.environ
assert not Path('/workspace/.git').exists()
assert not Path('/workspace/.env').exists()
assert not Path('/var/run/docker.sock').exists()
try:
    Path('/root/.mendtrace').read_bytes()
except (PermissionError,FileNotFoundError,IsADirectoryError):
    pass
else:
    raise AssertionError('private host state was readable')
for path in ['/workspace/src/app.py','/etc/owned-test']:
    try:
        Path(path).write_text('forbidden')
    except OSError:
        pass
    else:
        raise AssertionError('protected mount was writable')
s=socket.socket();s.settimeout(1)
assert s.connect_ex(('1.1.1.1',443)) != 0
s.close()
print('network-readonly-credentials-confirmed')
"""
    backend, result = run_fixed(owned_workspace, tmp_path, docker_cli, docker_image, code)
    assert result.status == ToolStatus.OK and 'confirmed' in result.stdout_preview
    actual = backend.last_inspection
    assert actual['network_mode'] == 'none' and actual['readonly_root'] is True
    assert actual['memory_bytes'] == 1024 ** 3 and actual['nano_cpus'] == 10 ** 9 and actual['pids'] == 128
    assert all(not mount['rw'] for mount in actual['mounts'] if mount['destination'].startswith('/workspace'))


def test_real_large_dual_output_stays_bounded_and_never_verified(owned_workspace, tmp_path, docker_cli, docker_image):
    code = "import os;os.write(1,b'x'*(11*1024*1024));os.write(2,b'y'*(11*1024*1024))"
    backend, result = run_fixed(owned_workspace, tmp_path, docker_cli, docker_image, code)
    assert result.status == ToolStatus.UNKNOWN
    assert backend.store.get(backend.lease.task_id)['state'] == 'blocked'
    refs = backend._artifact_refs(result.action_id)
    assert sum(ref.bytes for ref in refs) <= 10 * 1024 ** 2 and any(not ref.complete for ref in refs)


def test_real_oom_is_not_success_or_retry(owned_workspace, tmp_path, docker_cli, docker_image):
    # Force a resident working set, not merely a large zero-filled allocation.
    # Keep both the probe and the container cap finite; do not accept MemoryError
    # or an ordinary nonzero exit as evidence that the kernel OOM-killed it.
    code = """
blocks=[]
for _ in range(512):
    block=bytearray(1024*1024)
    for offset in range(0,len(block),4096):
        block[offset]=1
    blocks.append(block)
raise AssertionError('resident memory probe exceeded the container limit')
"""
    backend, result = run_fixed(owned_workspace, tmp_path, docker_cli, docker_image,
                               code, memory_bytes=64 * 1024 ** 2)
    assert backend.last_inspection['oom_killed'] is True, (backend.last_inspection, result.status, result.stderr_preview)
    assert result.status == ToolStatus.ERROR and result.summary == 'container_oom_killed'
    assert backend.store.get(backend.lease.task_id)['state'] == 'blocked'


def test_real_pids_and_tmpfs_limits(owned_workspace, tmp_path, docker_cli, docker_image):
    code = """
import errno,subprocess
from pathlib import Path
children=[];limited=False
try:
    for i in range(32):
        try:
            children.append(subprocess.Popen(['python','-I','-B','-c','import time;time.sleep(30)']))
        except OSError as error:
            assert error.errno==errno.EAGAIN
            limited=True
            break
    assert limited
finally:
    for child in children:
        child.kill();child.wait()
try:
    with Path('/tmp/large').open('wb') as output:
        for i in range(32): output.write(b'x'*1024*1024)
except OSError as error:
    assert error.errno==errno.ENOSPC
else:
    raise AssertionError('tmpfs limit did not apply')
print('pids-and-tmpfs-confirmed')
"""
    backend, result = run_fixed(owned_workspace, tmp_path, docker_cli, docker_image, code, pids=8, tmpfs_bytes=16 * 1024 ** 2)
    assert result.status == ToolStatus.OK and 'confirmed' in result.stdout_preview
    assert backend.last_inspection['pids'] == 8
