"""Read-only baselines and per-operation candidate copies, never writable source mounts."""
import csv
import io
import json
import os
import uuid
from dataclasses import dataclass
from pathlib import Path

from ..policy.paths import protected_write
from ..repository.editing import TextChange, apply_changes
from ..repository.git import MAX_OBJECT_BYTES, RepositoryError, bounded_files, git, raw_blob_hash, unlinked_path
from ..repository.patch import candidate_files, text_bytes
from ..repository.workspace import verify_handle, write_json
from ..tasks.spec import TaskSpec, canonical_json, digest, intrinsic_protected, relative_path
from .doctor import ExecutionUnavailable


def to_container(name):
    return '/workspace' if name == '.' else '/workspace/' + relative_path(name)


def tree_fingerprint(handle):
    files = candidate_files(handle)
    values = []
    for name, path in sorted(files.items()):
        values.append((name, digest(path.read_bytes()), None if os.name == 'nt' else path.stat().st_mode & 0o777))
    return digest(canonical_json(values).encode())


def mount_argument(source, target, *, readonly):
    unlinked_path(source)
    output = io.StringIO()
    fields = ['type=bind', 'source=' + str(source.absolute()), 'target=' + target]
    if readonly:
        fields.append('readonly')
    csv.writer(output, lineterminator='').writerow(fields)
    return output.getvalue()


@dataclass(frozen=True)
class Overlay:
    virtual_path: str
    source: Path
    directory: bool


@dataclass
class MountPlan:
    handle: object
    spec: TaskSpec
    root: Path
    baseline: Path
    overlays: tuple[Overlay, ...]
    before: dict[str, str]
    candidate_hash: str
    owner_token: str

    @classmethod
    def prepare(cls, handle, *, redactor=None, write_target=None):
        spec, _ = verify_handle(handle)
        if write_target is not None:
            relative_path(write_target)
            if not spec.allows(write_target) or protected_write(write_target):
                raise ExecutionUnavailable('write_target_outside_frozen_scope')
        initial_hash = tree_fingerprint(handle)
        files = candidate_files(handle)
        snapshot = json.loads((handle.root / 'snapshot.json').read_text(encoding='utf-8'))
        baseline = {entry['path']: entry for entry in snapshot['tree']}
        # This is control-plane validation, not execution of candidate modules.
        for name in sorted(set(files) | set(baseline)):
            before = baseline.get(name)
            path = files.get(name)
            changed = before is None or path is None or raw_blob_hash(path.read_bytes()) != before['blob']
            if not changed and os.name != 'nt':
                assert path is not None and before is not None
                changed = bool(path.stat().st_mode & 0o111) != (before['mode'] == '100755')
            if changed and not spec.allows(name):
                raise ExecutionUnavailable('candidate_changed_outside_frozen_scope')
            if before is not None and path is None:
                raise ExecutionUnavailable('candidate_deletion_not_supported_by_file_backend')
        declared_directories = tuple(spec.allowed_write_dirs)
        directories = tuple(name for name in declared_directories if (handle.checkout / name).is_dir()
                            or write_target is not None and write_target.startswith(name + '/'))
        for directory in directories:
            for name in set(files) | set(baseline):
                if name.startswith(directory + '/') and (intrinsic_protected(name) or protected_write(name)):
                    raise ExecutionUnavailable('directory_overlay_contains_protected_asset')
        direct = tuple(name for name in spec.allowed_write_files if not any(name.startswith(directory + '/') for directory in declared_directories)
                       and (name in files or name == write_target))
        if len(direct) + len(directories) > 128:
            raise ExecutionUnavailable('overlay_mount_count_exceeds_limit')
        for name in direct:
            if protected_write(name):
                raise ExecutionUnavailable('file_overlay_is_protected')
        area = handle.root / 'execution' / uuid.uuid4().hex
        unlinked_path(area)
        base = area / 'baseline'
        base.mkdir(parents=True)
        base.chmod(0o755)
        token = uuid.uuid4().hex
        write_json(area / 'owner.json', {'task_id': spec.task_id, 'input_hash': spec.input_hash, 'owner': token})
        for name, entry in baseline.items():
            if intrinsic_protected(name):
                continue
            target = base / name
            target.parent.mkdir(parents=True, exist_ok=True)
            for parent in [target.parent, *target.parent.parents]:
                if parent == area:
                    break
                parent.chmod(0o755)
            content = git(handle.cache, 'cat-file', 'blob', entry['blob'])
            if redactor is not None and any(value in content for value in redactor.values):
                raise ExecutionUnavailable('known_credential_in_execution_source')
            target.write_bytes(content)
            target.chmod(0o755 if entry['mode'] == '100755' else 0o644)
        before_hashes = {}
        overlays = []
        for index, (name, directory) in enumerate([*((name, False) for name in direct), *((name, True) for name in directories)]):
            source = area / 'overlays' / str(index)
            source.parent.mkdir(parents=True, exist_ok=True)
            if directory:
                source.mkdir()
                source.chmod(0o777)
                (base / name).mkdir(parents=True, exist_ok=True)
                for parent in [base / name, *(base / name).parents]:
                    if parent == area:
                        break
                    parent.chmod(0o755)
                selected = [(path, file) for path, file in files.items() if path.startswith(name + '/')]
            else:
                (base / name).parent.mkdir(parents=True, exist_ok=True)
                for parent in [(base / name).parent, *(base / name).parent.parents]:
                    if parent == area:
                        break
                    parent.chmod(0o755)
                if not (base / name).exists():
                    (base / name).write_bytes(b'')  # Mount target only; never a baseline evidence file.
                selected = [(name, files[name])] if name in files else []
                if not selected:
                    source.write_bytes(b'')  # Owned placeholder, promoted only after a validated write.
                    source.chmod(0o666)
            for virtual, path in selected:
                data = path.read_bytes()
                if redactor is not None and any(value in data for value in redactor.values):
                    raise ExecutionUnavailable('known_credential_in_execution_candidate')
                destination = source / virtual[len(name) + 1:] if directory else source
                destination.parent.mkdir(parents=True, exist_ok=True)
                if directory:
                    for parent in [destination.parent, *destination.parent.parents]:
                        if parent == source.parent:
                            break
                        parent.chmod(0o777)
                destination.write_bytes(data)
                destination.chmod(0o777 if os.name != 'nt' and path.stat().st_mode & 0o111 else 0o666)
                before_hashes[virtual] = digest(data)
            overlays.append(Overlay(name, source, directory))
        if tree_fingerprint(handle) != initial_hash:
            raise ExecutionUnavailable('concurrent_candidate_change_during_preparation')
        return cls(handle, spec, area, base, tuple(overlays), before_hashes, initial_hash, token)

    def mount_args(self, *, readonly_overlays=False):
        result = ['--mount', mount_argument(self.baseline, '/workspace', readonly=True)]
        for overlay in self.overlays:
            result += ['--mount', mount_argument(overlay.source, to_container(overlay.virtual_path), readonly=readonly_overlays)]
        return result

    def resulting_files(self):
        result = {}
        total = 0
        for overlay in self.overlays:
            entries = list(bounded_files(overlay.source, reject_hardlinks=True)) if overlay.directory else [overlay.source]
            for path in entries:
                unlinked_path(path)
                if not path.is_file() or path.stat().st_nlink != 1:
                    raise ExecutionUnavailable('candidate_overlay_is_not_regular')
                total += path.stat().st_size
                if total > MAX_OBJECT_BYTES:
                    raise ExecutionUnavailable('candidate_overlay_exceeds_limit')
                name = overlay.virtual_path + '/' + path.relative_to(overlay.source).as_posix() if overlay.directory else overlay.virtual_path
                if intrinsic_protected(name) or protected_write(name) or not self.spec.allows(name):
                    raise ExecutionUnavailable('candidate_overlay_contains_protected_path')
                result[name] = path
        return result

    def promote(self, *, target_path=None, readonly=False):
        if tree_fingerprint(self.handle) != self.candidate_hash:
            raise ExecutionUnavailable('concurrent_candidate_change_before_promotion')
        outputs = self.resulting_files()
        changes = []
        for name in sorted(set(self.before) | set(outputs)):
            path = outputs.get(name)
            data = path.read_bytes() if path is not None else None
            after = digest(data) if data is not None else None
            if name not in self.before and data == b'' and (readonly or name != target_path):
                continue  # An unwritten owned file-mount placeholder is not a new file.
            if after == self.before.get(name):
                continue
            if readonly or target_path is None or name != target_path:
                raise ExecutionUnavailable('unexpected_command_or_readonly_candidate_mutation')
            if data is None:
                raise ExecutionUnavailable('candidate_deletion_not_promoted')
            text_bytes(data)
            changes.append(TextChange(name, self.before.get(name), None, data.decode('utf-8')))
        if changes:
            try:
                return apply_changes(self.handle, changes)
            except RepositoryError:
                raise ExecutionUnavailable('candidate_promotion_precondition_failed') from None
        return None
