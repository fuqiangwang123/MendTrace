"""Original tests/config cannot be omitted, changed, deleted or replaced by links."""
from dataclasses import replace

import pytest

from mendtrace.execution.profiles import ExecutionProfile
from mendtrace.verification.integrity import check_assets, freeze_profile


def profile_for(handle):
    return freeze_profile(handle, ExecutionProfile('verify', 'sha256:' + 'a' * 64),
                          ('tests/test_app.py::test_bug', 'tests/test_app.py::test_regression'), ('tests/test_app.py::test_bug',))


def test_assets_come_from_frozen_git_and_source_changes_do_not_redefine_them(repair_input):
    source, _, handle, _, _, _ = repair_input
    frozen = profile_for(handle)
    (source / 'tests/test_app.py').write_bytes(b'user original changes\n')
    assert profile_for(handle).sha256 == frozen.sha256
    check_assets(handle, frozen)


@pytest.mark.parametrize('mutation', ['edit', 'delete', 'new_test', 'new_config', 'wrong_hash', 'hardlink'])
def test_tampered_or_missing_assets_never_pass(repair_input, tmp_path, mutation):
    _, _, handle, _, _, _ = repair_input
    profile = profile_for(handle)
    target = handle.checkout / 'tests/test_app.py'
    if mutation == 'edit':
        target.write_bytes(b'assert True\n')
    elif mutation == 'delete':
        target.unlink()
    elif mutation == 'new_test':
        (handle.checkout / 'tests/test_added.py').write_bytes(b'assert True\n')
    elif mutation == 'new_config':
        (handle.checkout / 'pytest.ini').write_bytes(b'[pytest]\naddopts=-k nothing\n')
    elif mutation == 'wrong_hash':
        profile = replace(profile, assets=(replace(profile.assets[0], sha256='b' * 64),))
    else:
        import os
        external = tmp_path / 'outside.py'
        external.write_bytes(target.read_bytes())
        target.unlink()
        os.link(external, target)
    with pytest.raises(ValueError):
        check_assets(handle, profile)


def test_changed_runner_configuration_is_rejected(repair_input):
    _, _, handle, _, _, _ = repair_input
    profile = profile_for(handle)
    for changed in [replace(profile, runner_hash='b' * 64), replace(profile, config_hash='b' * 64)]:
        with pytest.raises(ValueError, match='contract changed'):
            check_assets(handle, changed)


@pytest.mark.parametrize('writable', [False, True])
def test_configuration_cannot_be_omitted_or_declared_writable(repair_input, tmp_path, writable):
    from mendtrace.repository.git import git, inspect_repository
    from mendtrace.repository.workspace import prepare_workspace
    from mendtrace.tasks.spec import ProfileCatalog
    from tests.integration.test_verification_baseline import frozen_profile

    source, spec, _, _, _, tests = repair_input
    (source / 'pytest.ini').write_bytes(b'[pytest]\n')
    git(source, 'add', '.')
    git(source, '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-m', 'fixed config')
    sha = git(source, 'rev-parse', 'HEAD').decode().strip()
    spec = replace(spec, task_id='config', base_commit=sha,
                   allowed_write_files=spec.allowed_write_files + (('pytest.ini',) if writable else ()))
    handle = prepare_workspace(inspect_repository(source, sha), spec, tmp_path / 'other', profiles=ProfileCatalog(['exec'], ['verify']))
    if writable:
        with pytest.raises(ValueError, match='writable'):
            profile_for(handle)
    else:
        incomplete = frozen_profile('sha256:' + 'a' * 64, tests)
        with pytest.raises(ValueError, match='omitted'):
            check_assets(handle, incomplete)
        complete = profile_for(handle)
        assert {asset.path for asset in complete.assets} == {'tests/test_app.py', 'pytest.ini'}
