"""F001.1: result-contract wire behavior, without invoking models or tools."""
import json

import pytest

from mendtrace.runtime.contracts import ArtifactRef, ToolErrorCode, ToolResult, ToolStatus


@pytest.mark.parametrize("status", ["ok", "error", "denied", "timeout", "cancelled", "unknown"])
def test_all_statuses_roundtrip_without_inventing_process_evidence(status):
    result = ToolResult(tool_call_id="call-1", tool_name="read_file", status=ToolStatus(status), summary="中文结果")
    payload = json.loads(result.to_json())
    assert payload["status"] == status
    assert payload["exit_code"] is None
    assert payload["duration_ms"] is None
    assert payload["captured_bytes"] is None
    assert payload["observed_bytes"] is None
    assert ToolResult.from_json(result.to_json()) == result


def test_text_never_decides_success_or_failure():
    success = ToolResult(tool_call_id="a", tool_name="read_file", status=ToolStatus.OK, summary="Error is a word in this file")
    failure = ToolResult(tool_call_id="b", tool_name="edit_file", status=ToolStatus.ERROR, summary="No match")
    assert ToolResult.from_json(success.to_json()).status is ToolStatus.OK
    assert ToolResult.from_json(failure.to_json()).status is ToolStatus.ERROR


def test_artifact_reference_and_call_identity_survive_json():
    artifact = ArtifactRef(id="out-1", relative_path="task-1/stdout.txt", sha256="a" * 64,
                           media_type="text/plain", bytes=12, complete=False)
    result = ToolResult(task_id="task-1", action_id="act-1", tool_call_id="call-1", tool_name="bash",
                        status=ToolStatus.TIMEOUT, error_code=ToolErrorCode.EXECUTION_TIMEOUT,
                        exit_code=None, captured_bytes=12, observed_bytes=100,
                        truncated=True, duration_ms=1200.5, artifact_refs=(artifact,))
    payload = result.to_dict()
    assert payload["artifact_refs"][0]["complete"] is False
    assert payload["error_code"] == "execution_timeout"
    assert payload["task_id"] == "task-1" and payload["action_id"] == "act-1"
    assert ToolResult.from_dict(payload) == result


@pytest.mark.parametrize("overrides", [
    {"schema_version": 2}, {"schema_version": True}, {"status": "completed"},
    {"captured_bytes": -1}, {"captured_bytes": True}, {"duration_ms": float("nan")},
    {"duration_ms": float("inf")}, {"duration_ms": -1}, {"truncated": 1},
    {"exit_code": True}, {"tool_call_id": ""}, {"tool_name": 7}, {"summary": object()},
    {"artifact_refs": ("not-an-artifact",)},
])
def test_invalid_contract_values_fail_before_publication(overrides):
    arguments = {"tool_call_id": "call", "tool_name": "read_file", **overrides}
    with pytest.raises(ValueError):
        ToolResult(**arguments)


@pytest.mark.parametrize("payload", ['{}', '[]', 'null', '{"tool_call_id":"x","tool_name":"read","schema_version":99}',
                                     '{"tool_call_id":"x","tool_name":"read","future_field":1}', '{"broken"'])
def test_invalid_or_unknown_wire_versions_are_not_accepted(payload):
    with pytest.raises(ValueError):
        ToolResult.from_json(payload)


@pytest.mark.parametrize("path", ["../escape", "/absolute", "C:/private", "a\\b", "dir/file:stream", "."])
def test_artifact_references_cannot_point_outside_relative_artifact_space(path):
    with pytest.raises(ValueError):
        ArtifactRef(id="x", relative_path=path, sha256="a" * 64, media_type="text/plain", bytes=0, complete=True)


def test_known_zero_is_distinct_from_missing_process_evidence():
    unknown = ToolResult(tool_call_id="unknown", tool_name="legacy")
    actual_empty = ToolResult(tool_call_id="actual", tool_name="bash", status=ToolStatus.OK, exit_code=0,
                              captured_bytes=0, observed_bytes=0, duration_ms=0)
    assert unknown.status is ToolStatus.UNKNOWN
    assert unknown.to_dict()["captured_bytes"] is None
    assert actual_empty.to_dict()["captured_bytes"] == 0
    assert actual_empty.to_dict()["exit_code"] == 0
