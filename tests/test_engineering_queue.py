"""Prevent failed or unsynchronized development work from releasing dependent tasks."""
import pytest

from scripts.check_engineering import completion_errors


def accepted_task():
    return {"id": "F001.1", "status": "COMPLETED", "evidence": ["reviewed evidence"],
            "commit_sha": "a" * 40, "ci_status": "SUCCESS", "backup_status": "PUSH_VERIFIED", "depends_on": []}


@pytest.mark.parametrize("field,value", [
    ("ci_status", "FAILED"), ("backup_status", "PENDING"), ("commit_sha", "abc123"), ("evidence", []),
])
def test_incomplete_release_gate_cannot_mark_task_completed(field, value):
    task = accepted_task()
    task[field] = value
    assert completion_errors(task, {task["id"]: task})


def test_dependency_must_be_completed_before_downstream_completion():
    task = accepted_task()
    task["depends_on"] = ["F000.1"]
    assert completion_errors(task, {})
    assert completion_errors(task, {"F000.1": {"status": "REVIEW_REQUIRED"}})
    assert completion_errors(task, {"F000.1": {"status": "COMPLETED"}}) == []


def test_pending_work_is_allowed_without_completion_evidence():
    task = accepted_task()
    task.update(status="REVIEW_REQUIRED", ci_status="FAILED", commit_sha=None, evidence=[])
    assert completion_errors(task, {}) == []
