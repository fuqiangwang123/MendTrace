"""Cooperative single-writer guard for Codex development, not product task storage."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
import uuid
from pathlib import Path

if os.name == "nt":
    import msvcrt
else:
    import fcntl

SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,100}\Z")


def atomic_json(path: Path, value: dict) -> None:
    """Publish a complete checkpoint without truncating the previous version."""
    payload = json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        temporary = None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


class RunLock:
    """An OS lock auto-released when its holder exits; never unlink the lock file."""

    def __init__(self, state: Path, run_id: str):
        if not SAFE_ID.fullmatch(run_id):
            raise ValueError("invalid run ID")
        self.state = state.resolve()
        self.run_id = run_id
        self.handle = None

    def acquire(self) -> None:
        if self.handle is not None:
            raise RuntimeError("this guard already holds a lock")
        self.state.mkdir(parents=True, exist_ok=True)
        path = self.state / "run.lock"
        if path.is_symlink():
            raise ValueError("lock file cannot be a symlink")
        handle = path.open("a+b")
        if handle.seek(0, os.SEEK_END) == 0:
            handle.write(b"\0")
            handle.flush()
        handle.seek(0)
        try:
            if os.name == "nt":
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            handle.close()
            raise BlockingIOError("another development run holds the lock") from None
        self.handle = handle
        try:
            owner = self.state / "owner.json"
            if owner.exists():
                # Preserve prior owner evidence, including incomplete/corrupt JSON.
                archive = self.state / "owners" / (uuid.uuid4().hex + ".json")
                archive.parent.mkdir(exist_ok=True)
                archive.write_bytes(owner.read_bytes())
            atomic_json(owner, {"schema_version": 1, "run_id": self.run_id, "pid": os.getpid(), "state": "ACTIVE"})
        except BaseException:
            self.release()
            raise

    def release(self) -> None:
        if self.handle is not None:
            handle = self.handle
            self.handle = None
            try:
                handle.seek(0)
                if os.name == "nt":
                    msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
            finally:
                handle.close()

    def __enter__(self):
        self.acquire()
        return self

    def __exit__(self, *_):
        self.release()


def select_task(tasks: list[dict], feature_acceptance: dict | None = None) -> dict | None:
    """Recover an unfinished run first; otherwise select a ready approved task."""
    by_id = {task["id"]: task for task in tasks}
    if len(by_id) != len(tasks):
        raise ValueError("duplicate task IDs")
    for task in tasks:
        if any(dependency not in by_id for dependency in task["depends_on"]):
            raise ValueError("unknown task dependency")
    from scripts.check_engineering import dependency_ready

    for status in ("IN_PROGRESS", "REVIEW_REQUIRED"):
        for task in tasks:
            if not task["execution_authorized"] or task["status"] != status:
                continue
            if all(dependency_ready(task, by_id[dependency], feature_acceptance) for dependency in task["depends_on"]):
                return task
    if feature_acceptance is not None:
        for feature, record in feature_acceptance.items():
            members = [task for task in tasks if task.get("feature") == feature]
            base = [task for task in members if task["id"] != "F003.6"]
            if (feature == "F003" and base and record.get("status") != "COMPLETED"
                    and record.get("foundation", {}).get("status") not in {"COMPLETED", "BLOCKED"}
                    and all(task["execution_authorized"] and task["status"] in {"COMPLETED", "LOCAL_COMPLETED"} for task in base)):
                return {**base[-1], "selection_phase": "FEATURE_FOUNDATION_ACCEPTANCE"}
            if (members and record.get("status") not in {"COMPLETED", "BLOCKED"}
                    and all(task["status"] in {"COMPLETED", "LOCAL_COMPLETED"} for task in members)
                    and all(task["execution_authorized"] for task in members)):
                return {**members[-1], "selection_phase": "FEATURE_ACCEPTANCE"}
    for task in tasks:
        if task["execution_authorized"] and task["status"] == "PENDING" and all(
            dependency_ready(task, by_id[dependency], feature_acceptance) for dependency in task["depends_on"]
        ):
            return task
    return None


def save_checkpoint(state: Path, run_id: str, payload: dict) -> Path:
    """Only the matching active holder may advance its local recovery journal."""
    if not isinstance(payload, dict):
        raise TypeError("checkpoint must be a JSON object")
    if not SAFE_ID.fullmatch(run_id):
        raise ValueError("invalid run ID")
    owner = json.loads((state / "owner.json").read_text(encoding="utf-8"))
    if owner.get("run_id") != run_id or owner.get("state") != "ACTIVE":
        raise ValueError("checkpoint owner mismatch")
    # A matching but stale JSON owner cannot authorize writes after the holder died.
    probe = RunLock(state, run_id)
    handle = (state / "run.lock").open("r+b")
    try:
        try:
            if os.name == "nt":
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass  # Expected: the participating guard is still holding the OS lock.
        else:
            raise ValueError("checkpoint holder is no longer active")
    finally:
        handle.close()
    if payload.get("run_id") != run_id:
        raise ValueError("checkpoint run ID mismatch")
    target = probe.state / "checkpoints" / (run_id + ".json")
    if target.exists():
        prior = json.loads(target.read_text(encoding="utf-8"))
        atomic_json(target.with_suffix(".previous.json"), prior)
    atomic_json(target, payload)
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, default=Path(__file__).resolve().parent.parent / ".local/development")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("operation", choices=("hold", "checkpoint"))
    parser.add_argument("--input", type=Path)
    args = parser.parse_args()
    try:
        if args.operation == "checkpoint":
            if args.input is None:
                parser.error("checkpoint requires --input")
            payload = json.loads(args.input.read_text(encoding="utf-8"))
            save_checkpoint(args.state, args.run_id, payload)
            print("CHECKPOINT_SAVED", flush=True)
            return 0
        with RunLock(args.state, args.run_id):
            print(json.dumps({"run_id": args.run_id, "pid": os.getpid(), "lock": "HELD"}), flush=True)
            # Keep this tool session alive for the entire agent run. EOF releases safely.
            for line in sys.stdin:
                if line.strip() == "release":
                    break
            atomic_json(args.state / "owner.json", {
                "schema_version": 1, "run_id": args.run_id, "pid": os.getpid(), "state": "CLOSED",
            })
        return 0
    except (OSError, ValueError, TypeError) as error:
        print(type(error).__name__ + ": development guard could not proceed", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
