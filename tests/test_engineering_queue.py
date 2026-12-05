"""Prevent failed or unsynchronized development work from releasing dependent tasks."""
import pytest

from scripts.check_engineering import completion_errors, dependency_ready, feature_completion_errors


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


def test_local_completion_requires_commit_but_not_push_or_remote_ci():
    task = {**accepted_task(), "status": "LOCAL_COMPLETED", "ci_status": "NOT_RUN", "backup_status": "NOT_PUSHED"}
    assert completion_errors(task, {}) == []
    task["commit_sha"] = None
    assert completion_errors(task, {})


def test_local_dependency_only_releases_same_feature_until_feature_acceptance():
    dependency = {**accepted_task(), "feature": "F001", "status": "LOCAL_COMPLETED"}
    assert dependency_ready({"feature": "F001"}, dependency, {})
    assert not dependency_ready({"feature": "F002"}, dependency, {})
    assert not dependency_ready({"feature": "F002"}, dependency, {"F001": {"status": "REVIEW_REQUIRED"}})
    assert dependency_ready({"feature": "F002"}, dependency, {"F001": {"status": "COMPLETED"}})


@pytest.mark.parametrize("change", [{"ci_status": "FAILED"}, {"backup_status": "NOT_PUSHED"},
                                    {"evidence": []}, {"commit_sha": None}])
def test_feature_completion_preserves_strict_remote_acceptance(change):
    record = {**accepted_task(), **change}
    task = {**accepted_task(), "feature": "F001", "status": "LOCAL_COMPLETED"}
    assert feature_completion_errors("F001", record, [task], {"F001": []}, {"F001": record})


def test_unfinished_subtasks_and_unaccepted_feature_dependencies_cannot_complete_feature():
    record = accepted_task()
    task = {**accepted_task(), "feature": "F002", "status": "IN_PROGRESS"}
    assert feature_completion_errors("F002", record, [task], {"F002": ["F001"]}, {})
    task["status"] = "LOCAL_COMPLETED"
    assert not feature_completion_errors("F002", record, [task], {"F002": ["F001"]}, {"F001": record})


def test_f003_foundation_does_not_require_deferred_recovery_or_complete_whole_feature():
    record = accepted_task()
    tasks = [{**accepted_task(), "id": "F003.5", "feature": "F003", "status": "LOCAL_COMPLETED"},
             {**accepted_task(), "id": "F003.6", "feature": "F003", "status": "PENDING"}]
    features = {"F003": {"status": "PENDING", "foundation": record}}
    assert dependency_ready({"feature": "F004"}, tasks[0], features)
    assert not feature_completion_errors("F003", record, tasks, {"F003": []}, features, foundation=True)
    assert feature_completion_errors("F003", record, tasks, {"F003": []}, features)
