"""Drain two owner-supplied byte streams concurrently without launching commands."""
import math
import threading
from dataclasses import dataclass

from ..storage.database import StorageError
from .artifacts import CapturedOutput, CaptureLimits, EvidenceError


@dataclass(frozen=True)
class ExecutionCapture:
    stdout: CapturedOutput
    stderr: CapturedOutput
    exit_code: int | None
    timed_out: bool

    @property
    def evidence_complete(self):
        return all(output.ref is not None and output.ref.complete for output in (self.stdout, self.stderr))


def capture_streams(store, *, task_id, stdout, stderr, wait, stop, timeout,
                    action_id=None, limits=None):
    """The resource owner supplies wait(timeout) and stop(); neither may launch a fallback.

    wait raises TimeoutError on deadline; stop must terminate/wait for the owned resource
    and close its output. Both readers continue after quota or disk failures. A timeout
    never turns an incomplete execution into successful verification.
    """
    if type(timeout) not in (int, float) or not math.isfinite(timeout) or not 0 < timeout <= 86400:
        raise ValueError('finite capture deadline required')
    limits = limits or CaptureLimits()
    outputs, failures = {}, []
    with store.budget(task_id, limits, action_id=action_id) as budget:
        def read(name, stream):
            try:
                outputs[name] = store.capture_output(stream, limits, task_id=task_id, action_id=action_id,
                                                    media_type='text/plain', budget=budget)
            except (StorageError, EvidenceError, OSError, ValueError, TypeError):
                # Persistence failure may occur only after the stream is drained. Still
                # wait for the other reader; never report successful evidence on failure.
                failures.append(name)

        readers = [threading.Thread(target=read, args=(name, stream), daemon=True, name='mendtrace-capture-' + name)
                   for name, stream in [('stdout', stdout), ('stderr', stderr)]]
        for reader in readers:
            reader.start()
        timed_out = False
        exit_code = None
        try:
            try:
                exit_code = wait(timeout)
            except TimeoutError:
                timed_out = True
                stop()
        except BaseException:
            stop()
            raise
        finally:
            for reader in readers:
                reader.join(timeout=5)
        if any(reader.is_alive() for reader in readers):
            stop()
            raise EvidenceError('owned output streams did not close; capture remains unresolved')
        if failures or set(outputs) != {'stdout', 'stderr'}:
            raise EvidenceError('capture persistence failed; execution evidence is not verified')
        return ExecutionCapture(outputs['stdout'], outputs['stderr'], exit_code, timed_out)
