"""Real process contention/crash tests for the cooperative development guard."""
import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from scripts.development_guard import RunLock, atomic_json, save_checkpoint, select_task

GUARD = Path(__file__).resolve().parents[1] / "scripts/development_guard.py"


def test_second_process_cannot_write_while_guard_is_held(tmp_path):
    with RunLock(tmp_path, "first"):
        result = subprocess.run(
            [sys.executable, str(GUARD), "--state", str(tmp_path), "--run-id", "second", "hold"],
            input="release\n", capture_output=True, text=True, check=False, timeout=10,
        )
        assert result.returncode == 2
        assert json.loads((tmp_path / "owner.json").read_text())["run_id"] == "first"


def test_crashed_holder_releases_os_lock_and_owner_evidence_is_preserved(tmp_path):
    process = subprocess.Popen(
        [sys.executable, str(GUARD), "--state", str(tmp_path), "--run-id", "crash", "hold"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    try:
        assert json.loads(process.stdout.readline())["lock"] == "HELD"
        process.kill()
        process.wait(timeout=10)
        with RunLock(tmp_path, "recovered"):
            assert json.loads((tmp_path / "owner.json").read_text())["run_id"] == "recovered"
            assert any(json.loads(p.read_text())["run_id"] == "crash" for p in (tmp_path / "owners").glob("*.json"))
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=10)
        process.communicate(timeout=10)


def test_atomic_write_failure_does_not_destroy_last_checkpoint(tmp_path):
    target = tmp_path / "checkpoint.json"
    atomic_json(target, {"step": "tested"})
    with patch("scripts.development_guard.os.replace", side_effect=OSError("simulated disk failure")), pytest.raises(OSError):
        atomic_json(target, {"step": "new"})
    assert json.loads(target.read_text()) == {"step": "tested"}
    assert list(tmp_path.iterdir()) == [target]


def test_checkpoint_requires_active_matching_holder_and_preserves_previous(tmp_path):
    with RunLock(tmp_path, "run"):
        first = {"run_id": "run", "task_id": "F001.1", "next_action": "tests"}
        path = save_checkpoint(tmp_path, "run", first)
        save_checkpoint(tmp_path, "run", {**first, "next_action": "review"})
        assert json.loads(path.read_text())["next_action"] == "review"
        assert json.loads(path.with_suffix(".previous.json").read_text()) == first
        with pytest.raises(ValueError, match="mismatch"):
            save_checkpoint(tmp_path, "other", first)
    with pytest.raises(ValueError, match="no longer active"):
        save_checkpoint(tmp_path, "run", first)


@pytest.mark.parametrize("run_id", ["../escape", "", "a/b", "a" * 102])
def test_invalid_owner_ids_are_rejected_before_creating_paths(tmp_path, run_id):
    with pytest.raises(ValueError):
        RunLock(tmp_path / "not-created", run_id)
    assert not (tmp_path / "not-created").exists()


def task(name, status="PENDING", dependencies=(), authorized=True):
    return {"id": name, "status": status, "depends_on": list(dependencies), "execution_authorized": authorized}


def test_selection_recovers_and_respects_dependencies_authorization_and_completion():
    tasks = [task("done", "COMPLETED"), task("ready", dependencies=["done"]),
             task("resume", "IN_PROGRESS"), task("no-permission", authorized=False)]
    assert select_task(tasks)["id"] == "resume"
    tasks[2]["status"] = "COMPLETED"
    assert select_task(tasks)["id"] == "ready"
    tasks[1]["status"] = "BLOCKED"
    assert select_task(tasks) is None


def test_selector_rejects_unknown_or_duplicate_ids():
    with pytest.raises(ValueError):
        select_task([task("x", dependencies=["not-found"])])
    with pytest.raises(ValueError):
        select_task([task("x"), task("x")])


def test_lock_file_is_retained_after_normal_exit(tmp_path):
    with RunLock(tmp_path, "run"):
        pass
    assert (tmp_path / "run.lock").is_file()
    with RunLock(tmp_path, "second"):
        assert json.loads((tmp_path / "owner.json").read_text())["pid"] == os.getpid()


def test_invalid_checkpoint_shape_cannot_replace_current_state(tmp_path):
    with RunLock(tmp_path, "run"):
        target = save_checkpoint(tmp_path, "run", {"run_id": "run", "next_action": "review"})
        with pytest.raises(TypeError, match="JSON object"):
            save_checkpoint(tmp_path, "run", [])
        assert json.loads(target.read_text())["next_action"] == "review"
