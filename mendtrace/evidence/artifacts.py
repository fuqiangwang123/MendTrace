"""Bounded local evidence with SQLite quota reservations and verified references."""
import hashlib
import os
import stat
import threading
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from ..runtime.contracts import ArtifactRef
from ..storage.database import StorageError
from ..tasks.spec import identifier
from .events import Event, EventSink
from .redaction import Redactor


class EvidenceError(RuntimeError):
    """Evidence is absent, incomplete or cannot be verified."""


@dataclass(frozen=True)
class CaptureLimits:
    action_bytes: int = 10 * 1024 * 1024
    preview_bytes: int = 16 * 1024
    task_bytes: int = 100 * 1024 * 1024

    def __post_init__(self):
        if any(type(value) is not int or not 0 <= value <= 1024 ** 3 for value in
               (self.action_bytes, self.preview_bytes, self.task_bytes)):
            raise ValueError('invalid bounded capture limits')


@dataclass(frozen=True)
class CapturedOutput:
    ref: ArtifactRef | None
    preview: str
    observed_bytes: int
    preview_truncated: bool
    error: str | None


class CaptureBudget:
    def __init__(self, task_id, action_id, remaining):
        self.task_id, self.action_id, self.remaining = task_id, action_id, remaining
        self.lock = threading.Lock()

    def take(self, count):
        with self.lock:
            allowed = min(count, self.remaining)
            self.remaining -= allowed
            return allowed


def checked_path(path):
    """Control-plane files must not alias other files through links or junctions."""
    path = Path(path).absolute()
    for component in (path, *path.parents):
        if component.is_symlink() or component.resolve() != component:
            raise EvidenceError('linked evidence path rejected')
        if component.exists():
            info = component.stat()
            if getattr(info, 'st_file_attributes', 0) & 0x400 or (stat.S_ISREG(info.st_mode) and info.st_nlink != 1):
                raise EvidenceError('aliased evidence path rejected')
    return path


class ArtifactStore:
    def __init__(self, database, root, *, events=None, redactor=None):
        self.database = database
        self.root = checked_path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.redactor = redactor or Redactor()
        self.events = events or EventSink(database, redactor=self.redactor)

    @contextmanager
    def budget(self, task_id, limits, *, action_id=None):
        identifier(task_id)
        reservation = uuid.uuid4().hex
        with self.database.transaction() as connection:
            if not connection.execute('SELECT 1 FROM tasks WHERE id=?', (task_id,)).fetchone():
                raise EvidenceError('unknown evidence task')
            if action_id is not None and not connection.execute('SELECT 1 FROM actions WHERE id=? AND task_id=?', (action_id, task_id)).fetchone():
                raise EvidenceError('artifact action does not belong to task')
            used = connection.execute('SELECT COALESCE(SUM(bytes),0) FROM artifacts WHERE task_id=?', (task_id,)).fetchone()[0]
            reserved = connection.execute('SELECT COALESCE(SUM(reserved_bytes),0) FROM artifact_reservations WHERE task_id=?', (task_id,)).fetchone()[0]
            action_used = connection.execute('SELECT COALESCE(SUM(bytes),0) FROM artifacts WHERE task_id=? AND action_id=?',
                                             (task_id, action_id)).fetchone()[0] if action_id else 0
            # Reservations without a released result conservatively occupy the action
            # allowance too. Controlled actions are sequential; this also fails closed
            # if a caller accidentally opens two budgets for the same live action.
            action_reserved = reserved if action_id is not None else 0
            available = max(0, min(limits.action_bytes - action_used - action_reserved, limits.task_bytes - used - reserved))
            connection.execute('INSERT INTO artifact_reservations VALUES (?,?,?,?)', (reservation, task_id, available, time.time()))
        try:
            yield CaptureBudget(task_id, action_id, available)
        except BaseException:
            # Preserve the primary failure if cleanup also encounters a broken disk/DB.
            try:
                with self.database.transaction() as connection:
                    connection.execute('DELETE FROM artifact_reservations WHERE id=?', (reservation,))
            except StorageError:
                pass  # Stale reservation remains conservative evidence for inspection.
            raise
        else:
            with self.database.transaction() as connection:
                connection.execute('DELETE FROM artifact_reservations WHERE id=?', (reservation,))

    def capture(self, stream, limits=None, *, task_id, action_id=None, media_type='application/octet-stream'):
        output = self.capture_output(stream, limits, task_id=task_id, action_id=action_id, media_type=media_type)
        if output.ref is None:
            raise EvidenceError('capture failed; no valid artifact registered')
        return output.ref

    def capture_output(self, stream, limits=None, *, task_id, action_id=None,
                       media_type='application/octet-stream', budget=None):
        limits = limits or CaptureLimits()
        if budget is None:
            with self.budget(task_id, limits, action_id=action_id) as shared:
                return self.capture_output(stream, limits, task_id=task_id, action_id=action_id, media_type=media_type, budget=shared)
        if (budget.task_id, budget.action_id) != (task_id, action_id):
            raise EvidenceError('capture quota ownership mismatch')
        if not isinstance(media_type, str) or not media_type or len(media_type) > 128 or not media_type.isascii() or any(ord(c) < 32 for c in media_type):
            raise ValueError('invalid media type')
        artifact_id = uuid.uuid4().hex
        folder = checked_path(self.root / hashlib.sha256(task_id.encode()).hexdigest())
        path = folder / (artifact_id + '.bin')
        temporary = folder / (artifact_id + '.part')
        writer = None
        error = None
        observed = captured = redacted_bytes = 0
        preview = bytearray()
        digest = hashlib.sha256()
        redactor = self.redactor.stream()
        try:
            folder.mkdir(exist_ok=True)
            writer = temporary.open('xb')
        except OSError:
            error = 'artifact_open_failed'

        def consume(data):
            nonlocal captured, redacted_bytes, error, writer
            redacted_bytes += len(data)
            preview.extend(data[:max(0, limits.preview_bytes - len(preview))])
            count = budget.take(len(data))
            if count < len(data) and error is None:
                error = 'capture_limit'
            if writer is not None:
                try:
                    block = data[:count]
                    if writer.write(block) != len(block):
                        raise OSError('short artifact write')
                    digest.update(block)
                    captured += len(block)
                except OSError:
                    error = 'artifact_write_failed'
                    try:
                        writer.close()
                    except OSError:
                        pass
                    writer = None

        try:
            while True:
                block = stream.read(65536)
                if not block:
                    break
                if not isinstance(block, bytes) or len(block) > 65536:
                    raise ValueError('capture source violated bounded byte reads')
                observed += len(block)
                consume(redactor.feed(block))
            consume(redactor.feed(final=True))
        except (OSError, ValueError):
            error = 'stream_read_failed'
            consume(redactor.feed(final=True))
        if writer is not None:
            try:
                writer.flush()
                os.fsync(writer.fileno())
                writer.close()
                checked_path(temporary)
                os.replace(temporary, path)
            except OSError:
                error = 'artifact_finalize_failed'
            finally:
                try:
                    writer.close()
                except OSError:
                    error = 'artifact_finalize_failed'
        preview_text = preview.decode('utf-8', errors='replace')
        if not path.is_file():
            return CapturedOutput(None, preview_text, observed, redacted_bytes > len(preview), error or 'artifact_missing')
        checked_path(path)
        if path.stat().st_size != captured or self._hash(path) != digest.hexdigest():
            raise EvidenceError('captured file integrity mismatch; unregistered evidence retained')
        ref = ArtifactRef(artifact_id, path.relative_to(self.root).as_posix(), digest.hexdigest(), media_type, captured, error is None)
        with self.database.transaction() as connection:
            connection.execute('INSERT INTO artifacts VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',
                               (ref.id, task_id, action_id, ref.relative_path, ref.sha256, ref.bytes, ref.media_type,
                                int(ref.complete), observed, preview_text, int(redacted_bytes > len(preview)), error, time.time()))
            self.events.emit(Event(task_id, 'artifact.captured', {'artifact_id': ref.id, 'sha256': ref.sha256,
                                  'bytes': captured, 'complete': ref.complete, 'error': error}, action_id=action_id), connection=connection)
        return CapturedOutput(ref, preview_text, observed, redacted_bytes > len(preview), error)

    @staticmethod
    def _hash(path):
        digest = hashlib.sha256()
        with path.open('rb') as source:
            for chunk in iter(lambda: source.read(65536), b''):
                digest.update(chunk)
        return digest.hexdigest()

    def verify(self, ref, *, task_id, require_complete=True):
        with self.database.transaction() as connection:
            row = connection.execute('SELECT * FROM artifacts WHERE id=? AND task_id=?', (ref.id, task_id)).fetchone()
        if row is None or any(row[key] != getattr(ref, key) for key in ('relative_path', 'sha256', 'bytes', 'media_type', 'complete')):
            raise EvidenceError('artifact reference differs from registered evidence')
        path = checked_path(self.root / ref.relative_path)
        if not path.is_relative_to(self.root) or not path.is_file() or path.stat().st_size != ref.bytes or self._hash(path) != ref.sha256:
            raise EvidenceError('artifact missing or hash mismatch')
        if require_complete and not ref.complete:
            raise EvidenceError('required artifact capture is incomplete')
        return path

    def inspect_orphans(self, task_id):
        """Read-only crash inspection; never delete or register an unproven file."""
        identifier(task_id)
        folder = checked_path(self.root / hashlib.sha256(task_id.encode()).hexdigest())
        with self.database.transaction() as connection:
            known = {row[0] for row in connection.execute('SELECT relative_path FROM artifacts WHERE task_id=?', (task_id,))}
        orphans = []
        if folder.exists():
            for index, path in enumerate(folder.iterdir()):
                if index >= 10000:
                    raise EvidenceError('orphan inspection exceeds bounded file count')
                checked_path(path)
                relative = path.relative_to(self.root).as_posix()
                if path.is_file() and relative not in known:
                    orphans.append({'relative_path': relative, 'bytes': path.stat().st_size, 'sha256': self._hash(path),
                                    'reason': 'unregistered_crash_or_failed_capture'})
        return sorted(orphans, key=lambda item: item['relative_path'])
