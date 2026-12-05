"""F004.1 virtual path boundary tests over a real temporary filesystem."""
import os
import subprocess
from types import SimpleNamespace

import pytest

from mendtrace.policy.paths import PathMapper, PolicyDenied, check_glob
from mendtrace.tasks.spec import TaskSpec, digest


@pytest.fixture
def mapper(tmp_path):
    checkout = tmp_path / 'checkout'
    (checkout / 'src').mkdir(parents=True)
    (checkout / 'src/app.py').write_bytes(b'value = 1\n')
    spec = TaskSpec(task_id='path-test', source_type='test_failure', issue_snapshot='offline',
                    repository_id='repo', base_commit='a' * 40,
                    allowed_write_files=(), allowed_write_dirs=('src',), protected_paths=('frozen',),
                    execution_profile_id='offline', verification_profile_id='offline')
    return PathMapper(SimpleNamespace(checkout=checkout), spec)


@pytest.mark.parametrize('name', ['../escape', '/absolute', 'C:/escape', '//host/share',
                                  'src/../app.py', 'src//app.py', 'src/./app.py',
                                  'src/app.py:stream', 'src\\app.py', 'src/NUL', 'src/x.'])
def test_noncanonical_paths_are_rejected(mapper, name):
    with pytest.raises(ValueError):
        mapper.resolve(name, write=True)


@pytest.mark.parametrize('name', ['.git/config', 'src/.env', 'src/.env.local',
                                  'tests/test_app.py', 'src/test_app.py', 'src/runner.py',
                                  'pyproject.toml', 'frozen/app.py'])
def test_protected_and_out_of_scope_writes_are_rejected(mapper, name):
    with pytest.raises(PolicyDenied):
        mapper.resolve(name, write=True)


def test_canonical_file_and_directory_and_missing_write(mapper):
    assert mapper.resolve('src/app.py') == mapper.handle.checkout / 'src/app.py'
    assert mapper.resolve('.', directory=True) == mapper.handle.checkout
    assert mapper.resolve('src', directory=True) == mapper.handle.checkout / 'src'
    assert mapper.resolve('src/new.py', write=True) == mapper.handle.checkout / 'src/new.py'
    assert mapper.precondition('src/new.py') == {'sha256': None, 'mode': None}
    assert not (mapper.handle.checkout / 'src/new.py').exists()


def test_file_directory_shape_is_enforced(mapper):
    with pytest.raises(PolicyDenied):
        mapper.resolve('src')
    with pytest.raises(PolicyDenied):
        mapper.resolve('src/app.py', directory=True)
    assert mapper.resolve('src/app.py', directory=True, allow_file=True).is_file()


def test_case_alias_is_not_reinterpreted(mapper):
    with pytest.raises(ValueError):
        mapper.resolve('SRC/app.py')
    with pytest.raises(ValueError):
        mapper.resolve('src/APP.py')


def test_hardlink_target_rejected_without_changing_outside_file(mapper, tmp_path):
    outside = tmp_path / 'outside.py'
    outside.write_bytes(b'protected outside')
    os.link(outside, mapper.handle.checkout / 'src/link.py')
    with pytest.raises(PolicyDenied):
        mapper.resolve('src/link.py')
    with pytest.raises(PolicyDenied):
        mapper.resolve('src/link.py', write=True)
    assert outside.read_bytes() == b'protected outside'


def test_directory_link_and_execution_time_replacement_are_rejected(mapper, tmp_path):
    # Windows junctions do not require enabling Developer Mode or changing system settings.
    outside = tmp_path / 'outside'
    outside.mkdir()
    (outside / 'private.py').write_bytes(b'outside')
    target = mapper.handle.checkout / 'src/swap'
    target.mkdir()
    assert mapper.resolve('src/swap/new.py', write=True) == target / 'new.py'
    target.rmdir()
    if os.name == 'nt':
        result = subprocess.run(['cmd', '/c', 'mklink', '/J', str(target), str(outside)],
                                check=False, capture_output=True, timeout=10)
        assert result.returncode == 0
    else:
        target.symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError):
        mapper.resolve('src/swap/private.py', write=True)
    assert (outside / 'private.py').read_bytes() == b'outside'
    # Remove only this test-created link, leaving the external target intact.
    if os.name == 'nt':
        target.rmdir()
    else:
        target.unlink()


def test_precondition_tracks_real_content_changes(mapper):
    path = mapper.handle.checkout / 'src/app.py'
    before = mapper.precondition('src/app.py')
    assert before['sha256'] == digest(b'value = 1\n')
    path.write_bytes(b'value = 2\n')
    after = mapper.precondition('src/app.py')
    assert after['sha256'] == digest(b'value = 2\n')
    assert before != after


@pytest.mark.parametrize('pattern', ['../*', 'src/../*', '/tmp/*', 'C:/*', 'src\\*', None, '', 'src/\x00*', 'src/\x7f*'])
def test_glob_cannot_escape_virtual_root(pattern):
    with pytest.raises(PolicyDenied):
        check_glob(pattern)


@pytest.mark.parametrize('pattern', ['**/*.py', 'src/*', 'src/[ab].py'])
def test_relative_globs_remain_usable(pattern):
    assert check_glob(pattern) is None


def test_task_contract_rejects_protected_write_overlap(mapper):
    from dataclasses import replace

    with pytest.raises(ValueError, match='write scope overlaps protected paths'):
        replace(mapper.spec, protected_paths=('src/frozen.py',))
