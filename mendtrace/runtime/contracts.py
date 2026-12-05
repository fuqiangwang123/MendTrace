"""Versioned execution facts shared by tools, state, policy and verification."""
from __future__ import annotations

import json
import math
import re
from dataclasses import asdict, dataclass, fields
from enum import Enum
from pathlib import PurePosixPath


class ToolStatus(str, Enum):
    OK = "ok"
    ERROR = "error"
    DENIED = "denied"
    TIMEOUT = "timeout"
    CANCELLED = "cancelled"
    UNKNOWN = "unknown"


class ToolErrorCode(str, Enum):
    INVALID_ARGUMENTS = "invalid_arguments"
    UNKNOWN_TOOL = "unknown_tool"
    TOOL_EXCEPTION = "tool_exception"
    POLICY_DENIED = "policy_denied"
    EXECUTION_TIMEOUT = "execution_timeout"
    CANCELLED = "cancelled"
    LEGACY_UNSTRUCTURED = "legacy_unstructured"
    INTERNAL_ERROR = "internal_error"
    OPERATION_FAILED = "operation_failed"


def _text(value: object, field: str, *, optional: bool = False, allow_empty: bool = False) -> None:
    if optional and value is None:
        return
    if not isinstance(value, str) or (not allow_empty and not value.strip()):
        raise ValueError(f"{field} must be a string of the required shape")


def _count(value: object, field: str, *, optional: bool = False) -> None:
    if optional and value is None:
        return
    if type(value) is not int or value < 0:
        raise ValueError(f"{field} must be a nonnegative integer")


@dataclass(frozen=True)
class ArtifactRef:
    id: str
    relative_path: str
    sha256: str
    media_type: str
    bytes: int
    complete: bool

    def __post_init__(self) -> None:
        for name in ("id", "relative_path", "sha256", "media_type"):
            _text(getattr(self, name), name)
        path = PurePosixPath(self.relative_path)
        if (path.is_absolute() or ".." in path.parts or self.relative_path == "."
                or "\\" in self.relative_path or ":" in self.relative_path
                or any(ord(character) < 32 for character in self.relative_path)):
            raise ValueError("artifact path must stay in relative artifact space")
        if not re.fullmatch(r"[0-9a-f]{64}", self.sha256):
            raise ValueError("artifact SHA256 must be canonical hexadecimal")
        _count(self.bytes, "bytes")
        if type(self.complete) is not bool:
            raise ValueError("complete must be boolean")


@dataclass(frozen=True)
class ToolResult:
    tool_call_id: str
    tool_name: str
    task_id: str | None = None
    action_id: str | None = None
    schema_version: int = 1
    status: ToolStatus = ToolStatus.UNKNOWN
    error_code: ToolErrorCode | None = None
    summary: str = ""
    exit_code: int | None = None
    stdout_preview: str = ""
    stderr_preview: str = ""
    artifact_refs: tuple[ArtifactRef, ...] = ()
    truncated: bool = False
    captured_bytes: int | None = None
    observed_bytes: int | None = None
    duration_ms: float | None = None

    def __post_init__(self) -> None:
        if type(self.schema_version) is not int or self.schema_version != 1:
            raise ValueError("unsupported ToolResult schema version")
        _text(self.tool_call_id, "tool_call_id")
        _text(self.tool_name, "tool_name")
        _text(self.task_id, "task_id", optional=True)
        _text(self.action_id, "action_id", optional=True)
        for name in ("summary", "stdout_preview", "stderr_preview"):
            _text(getattr(self, name), name, allow_empty=True)
        try:
            object.__setattr__(self, "status", ToolStatus(self.status))
            if self.error_code is not None:
                object.__setattr__(self, "error_code", ToolErrorCode(self.error_code))
        except (ValueError, TypeError):
            raise ValueError("unknown result status or error code") from None
        if self.exit_code is not None and type(self.exit_code) is not int:
            raise ValueError("exit_code must be integer or null")
        if type(self.truncated) is not bool:
            raise ValueError("truncated must be boolean")
        _count(self.captured_bytes, "captured_bytes", optional=True)
        _count(self.observed_bytes, "observed_bytes", optional=True)
        if self.duration_ms is not None and (
            type(self.duration_ms) not in (int, float) or self.duration_ms < 0
            or (type(self.duration_ms) is float and not math.isfinite(self.duration_ms))
        ):
            raise ValueError("duration_ms must be finite and nonnegative or null")
        if not isinstance(self.artifact_refs, (list, tuple)) or any(
            not isinstance(artifact, ArtifactRef) for artifact in self.artifact_refs
        ):
            raise ValueError("artifact_refs must contain ArtifactRef objects")
        object.__setattr__(self, "artifact_refs", tuple(self.artifact_refs))

    def to_dict(self) -> dict:
        payload = asdict(self)
        payload["status"] = self.status.value
        payload["error_code"] = self.error_code.value if self.error_code is not None else None
        payload["artifact_refs"] = [asdict(artifact) for artifact in self.artifact_refs]
        return payload

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, allow_nan=False)

    @classmethod
    def from_dict(cls, payload: dict) -> ToolResult:
        if not isinstance(payload, dict) or set(payload).difference(field.name for field in fields(cls)):
            raise ValueError("invalid ToolResult object fields")
        arguments = dict(payload)
        references = arguments.get("artifact_refs", [])
        try:
            if not isinstance(references, list):
                raise TypeError("artifact_refs wire value must be a list")
            arguments["artifact_refs"] = tuple(ArtifactRef(**reference) for reference in references)
            return cls(**arguments)
        except (TypeError, ValueError):
            # Do not echo possibly sensitive payload values into logs.
            raise ValueError("invalid ToolResult object") from None

    @classmethod
    def from_json(cls, serialized: str) -> ToolResult:
        try:
            payload = json.loads(serialized)
        except (TypeError, ValueError):
            raise ValueError("invalid ToolResult JSON") from None
        return cls.from_dict(payload)
