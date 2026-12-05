"""Freeze protected test/config bytes from Git; never import target modules."""
import json
from pathlib import PurePosixPath

from ..policy.paths import protected_write
from ..repository.git import git, unlinked_path
from ..repository.patch import candidate_files
from ..repository.workspace import verify_handle
from ..tasks.lifecycle import StateConflict
from ..tasks.spec import digest
from .contracts import VerificationAsset, VerificationProfile, case_path
from .runner import config_hash, runner_hash


def protected_asset(name, spec):
    basename = PurePosixPath(name).name.casefold()
    return (protected_write(name) or basename in {'setup.py', '.coveragerc', 'requirements.txt', 'poetry.lock', 'uv.lock'}
            or any(name == path or name.startswith(path + '/') for path in spec.protected_paths))


def baseline_tree(handle):
    verify_handle(handle)
    return {entry['path']: entry for entry in json.loads((handle.root / 'snapshot.json').read_text(encoding='utf-8'))['tree']}


def freeze_assets(handle, case_ids):
    spec, _ = verify_handle(handle)
    tree = baseline_tree(handle)
    required = {name for name in tree if protected_asset(name, spec)} | {case_path(case) for case in case_ids}
    if not required or not required <= set(tree):
        raise StateConflict('fixed verification assets absent from baseline')
    return tuple(VerificationAsset(name, digest(git(handle.cache, 'cat-file', 'blob', tree[name]['blob']))) for name in sorted(required))


def freeze_profile(handle, execution, case_ids, baseline_failed):
    profile = VerificationProfile(execution.id, execution, freeze_assets(handle, case_ids),
                                   tuple(case_ids), tuple(baseline_failed), runner_hash(), config_hash())
    check_assets(handle, profile)
    return profile


def check_assets(handle, profile):
    spec, _ = verify_handle(handle)
    if (spec.verification_profile_id != profile.id or profile.runner_hash != runner_hash()
            or profile.config_hash != config_hash()):
        raise StateConflict('trusted verification contract changed')
    baseline = baseline_tree(handle)
    declared = {asset.path for asset in profile.assets}
    required = {name for name in baseline if protected_asset(name, spec)} | {case_path(case) for case in profile.case_ids}
    if not required <= declared:
        raise StateConflict('verification profile omitted protected tests or configuration')
    current = candidate_files(handle)  # rejects links/hardlinks before reading
    if any(protected_asset(name, spec) and name not in baseline for name in current):
        raise StateConflict('candidate added protected verification assets')
    for asset in profile.assets:
        target = handle.checkout / asset.path
        unlinked_path(target)
        if (spec.allows(asset.path) or asset.path not in baseline
                or digest(git(handle.cache, 'cat-file', 'blob', baseline[asset.path]['blob'])) != asset.sha256
                or asset.path not in current or target.stat().st_size != baseline[asset.path]['size']
                or digest(target.read_bytes()) != asset.sha256):
            raise StateConflict('verification asset is writable, changed or absent from frozen input')
