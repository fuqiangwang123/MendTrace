"""Owned snapshots and verified promotion protect canonical workspaces and concurrent edits."""
import csv
import io
from dataclasses import replace
from pathlib import Path

import pytest

from mendtrace.execution.doctor import ExecutionUnavailable
from mendtrace.execution.paths import MountPlan, mount_argument, to_container, tree_fingerprint
from mendtrace.repository.git import git, inspect_repository
from mendtrace.repository.workspace import prepare_workspace
from mendtrace.tasks.spec import ProfileCatalog


def test_plan_never_mounts_canonical_candidate_or_private_control_files(owned_workspace):
    _, spec, handle = owned_workspace
    plan = MountPlan.prepare(handle)
    assert (plan.baseline / 'src/app.py').read_bytes() == b'value = 1\n'
    assert not (plan.baseline / '.git').exists()
    assert not (plan.baseline / 'task.json').exists() and not (plan.baseline / 'owner.json').exists()
    for index, argument in enumerate(plan.mount_args()):
        if argument != '--mount':
            fields = next(csv.reader([argument]))
            source = Path(next(field.split('=', 1)[1] for field in fields if field.startswith('source=')))
            assert source.is_relative_to(plan.root) and not source.is_relative_to(handle.checkout)
    assert plan.candidate_hash == tree_fingerprint(handle)
    assert spec.input_hash == plan.spec.input_hash


def test_only_validated_target_changes_are_promoted_through_f002(owned_workspace):
    source, _, handle = owned_workspace
    plan = MountPlan.prepare(handle, write_target='src/app.py')
    overlay = plan.overlays[0].source / 'app.py'
    overlay.write_bytes(b'value = 2\n')
    assert (handle.checkout / 'src/app.py').read_bytes() == b'value = 1\n'
    token = plan.promote(target_path='src/app.py')
    assert token and (handle.checkout / 'src/app.py').read_bytes() == b'value = 2\n'
    assert (source / 'src/app.py').read_bytes() == b'value = 1\n'
    assert (handle.root / 'edits' / token / 'journal.json').is_file()


def test_user_concurrent_candidate_changes_are_never_overwritten(owned_workspace):
    _, _, handle = owned_workspace
    plan = MountPlan.prepare(handle, write_target='src/app.py')
    (plan.overlays[0].source / 'app.py').write_bytes(b'proposed\n')
    (handle.checkout / 'src/app.py').write_bytes(b'user change\n')
    with pytest.raises(ExecutionUnavailable, match='concurrent_candidate'):
        plan.promote(target_path='src/app.py')
    assert (handle.checkout / 'src/app.py').read_bytes() == b'user change\n'
    assert (plan.overlays[0].source / 'app.py').read_bytes() == b'proposed\n'


@pytest.mark.parametrize('kind', ['readonly', 'command', 'protected', 'link'])
def test_unexpected_changes_are_retained_and_not_promoted(owned_workspace, kind, tmp_path):
    _, _, handle = owned_workspace
    plan = MountPlan.prepare(handle, write_target='src/app.py')
    overlay = plan.overlays[0].source
    if kind == 'protected':
        (overlay / 'test_fake.py').write_bytes(b'fake')
    elif kind == 'link':
        import os
        external = tmp_path / 'external'
        external.write_bytes(b'external')
        os.link(external, overlay / 'linked.py')
    else:
        (overlay / 'app.py').write_bytes(b'unexpected')
    with pytest.raises((ExecutionUnavailable, ValueError)):
        plan.promote(readonly=kind == 'readonly')
    assert (handle.checkout / 'src/app.py').read_bytes() == b'value = 1\n'


def test_protected_assets_inside_directory_scope_block_mount_plan(owned_workspace, tmp_path):
    source, old, _ = owned_workspace
    (source / 'src/test_protected.py').write_bytes(b'assert True\n')
    git(source, 'add', '.')
    git(source, '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-m', 'protected fixture')
    sha = git(source, 'rev-parse', 'HEAD').decode().strip()
    snapshot = inspect_repository(source, sha)
    spec = replace(old, task_id='protected', base_commit=sha)
    handle = prepare_workspace(snapshot, spec, tmp_path / 'protected-managed', profiles=ProfileCatalog(['exec'], ['verify']))
    with pytest.raises(ExecutionUnavailable, match='protected_asset'):
        MountPlan.prepare(handle)


def test_empty_new_file_is_promoted_and_unchanged_placeholders_are_not(owned_workspace):
    _, _, handle = owned_workspace
    plan = MountPlan.prepare(handle, write_target='src/new.py')
    (plan.overlays[0].source / 'new.py').write_bytes(b'')
    assert plan.promote(target_path='src/new.py')
    assert (handle.checkout / 'src/new.py').is_file() and (handle.checkout / 'src/new.py').read_bytes() == b''


def test_csv_mount_values_preserve_commas_spaces_and_unicode(tmp_path):
    path = tmp_path / 'space and comma,中文'
    path.mkdir()
    fields = next(csv.reader(io.StringIO(mount_argument(path, '/workspace/src', readonly=True))))
    assert fields == ['type=bind', 'source=' + str(path.absolute()), 'target=/workspace/src', 'readonly']
    assert to_container('.') == '/workspace' and to_container('src/a.py') == '/workspace/src/a.py'
    with pytest.raises(ValueError):
        to_container('../outside')
