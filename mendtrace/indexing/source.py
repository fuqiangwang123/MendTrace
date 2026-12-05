"""Version-checked, policy-filtered reads from an owned managed worktree only."""
import os
import stat
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from ..policy.paths import PathMapper, PolicyDenied
from ..repository.git import bounded_files, git
from ..repository.workspace import verify_handle
from ..tasks.lifecycle import StateConflict
from ..tasks.spec import canonical_json, digest
from ..tools.base import FILE_MUTATION_LOCK
from .python_ast import MAX_SOURCE_BYTES

_SKIP = {'credentials','secrets','.git','.venv','venv','node_modules','__pycache__','.tox','dist','build','site-packages'}


class IndexCancelled(StateConflict):
    """Persistent task cancellation observed during an indexing read."""


@dataclass(frozen=True)
class SourceSnapshot:
    input_hash: str
    scope: str
    files: Mapping[str,bytes]
    sha256: str


class IndexSource:
    def __init__(self, store, handle):
        self.store, self.handle = store, handle

    def _state(self, expected=None):
        spec = self.store.spec(self.handle.task_id)
        task = self.store.get(spec.task_id)
        if task['cancel_requested'] or task['state'] == 'cancelled':
            raise IndexCancelled('index_cancelled')
        if (spec.input_hash != self.handle.input_hash or expected is not None and spec.input_hash != expected
                ):
            raise StateConflict('index_inputs_changed_or_cancelled')
        return spec

    def _read(self, name, mapper):
        path = mapper.resolve(name)
        before = path.lstat()
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > MAX_SOURCE_BYTES:
            raise PolicyDenied('index_source_bounds_or_link')
        with path.open('rb') as stream:
            opened = os.fstat(stream.fileno())
            if ((opened.st_dev,opened.st_ino) != (before.st_dev,before.st_ino)
                    or not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1 or opened.st_size > MAX_SOURCE_BYTES):
                raise PolicyDenied('index_descriptor_changed')
            raw = stream.read(MAX_SOURCE_BYTES+1)
        mapper.resolve(name)
        after = path.lstat()
        if ((after.st_dev,after.st_ino) != (opened.st_dev,opened.st_ino)
                or after.st_mtime_ns != opened.st_mtime_ns or after.st_size != len(raw) or len(raw) > MAX_SOURCE_BYTES):
            raise PolicyDenied('index_source_changed_during_read')
        return raw

    def collect(self, scope='.'):
        with FILE_MUTATION_LOCK:
            verified, _ = verify_handle(self.handle)
            spec = self._state()
            if verified.input_hash != spec.input_hash:
                raise StateConflict('index_workspace_input_mismatch')
            mapper = PathMapper(self.handle,spec)
            location = mapper.resolve(scope,directory=True,allow_file=True)
            if not location.exists() or scope != '.' and any(part.startswith('.') for part in scope.split('/')):
                raise PolicyDenied('index_scope_unavailable')
            # Reject links/junctions before safe Git enumeration can descend through them.
            physical = set()
            for path in bounded_files(self.handle.checkout,skip_git=True,reject_hardlinks=True):
                self._state(spec.input_hash)
                physical.add(path.relative_to(self.handle.checkout).as_posix())
            names = git(self.handle.checkout,'ls-files','--cached','--others','--exclude-standard','-z').decode('utf-8').split('\0')
            ignored = set(git(self.handle.checkout,'ls-files','--cached','--ignored','--exclude-standard','-z').decode('utf-8').split('\0'))
            if len(names) > 10001:
                raise ValueError('index_enumeration_limit')
            files: dict[str, bytes] = {}
            total = 0
            for name in sorted(set(names)-ignored):
                if not name or name not in physical or not name.endswith('.py'):
                    continue
                parts = name.split('/')
                if any(part.startswith('.') or part.casefold() in _SKIP for part in parts):
                    continue
                if scope != '.' and name != scope and not name.startswith(scope+'/'):
                    continue
                if len(name)>1024 or len(files)>=512:
                    raise ValueError('index_file_limit')
                self._state(spec.input_hash)
                raw = self._read(name,mapper)
                total += len(raw)
                if total > 32*1024*1024:
                    raise ValueError('index_total_source_limit')
                files[name] = raw
            self._state(spec.input_hash)
            checksum = digest(canonical_json({'input_hash':spec.input_hash,'scope':scope,
                'files':{name:digest(raw) for name,raw in files.items()}}).encode())
            return SourceSnapshot(spec.input_hash,scope,MappingProxyType(files),checksum)

    def revalidate(self, snapshot):
        current = self.collect(snapshot.scope)
        if current.sha256 != snapshot.sha256 or current.input_hash != snapshot.input_hash:
            raise PolicyDenied('index_source_changed')
