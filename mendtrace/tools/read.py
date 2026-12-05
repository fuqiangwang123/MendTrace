"""File reading with line numbers."""

from pathlib import Path
from typing import ClassVar

from ..runtime.contracts import ToolErrorCode
from .base import OperationOutcome, StructuredTool


class ReadFileTool(StructuredTool):
    name = "read_file"
    description = (
        "Read a file's contents with line numbers. "
        "Always read a file before editing it."
    )
    parameters: ClassVar[dict] = {
        "type": "object",
        "properties": {
            "file_path": {
                "type": "string",
                "description": "Path to the file",
            },
            "offset": {
                "type": "integer",
                "minimum": 1,
                "description": "Start line (1-based). Default 1.",
            },
            "limit": {
                "type": "integer",
                "minimum": 1,
                "description": "Max lines to read. Default 2000.",
            },
        },
        "required": ["file_path"],
    }

    def _operate(self, file_path: str, offset: int = 1, limit: int = 2000) -> OperationOutcome:
        try:
            p = Path(file_path).expanduser().resolve()
            if not p.exists():
                return OperationOutcome.failed(f"Error: {file_path} not found")
            if not p.is_file():
                return OperationOutcome.failed(f"Error: {file_path} is a directory, not a file")

            text = p.read_text(encoding="utf-8", errors="replace")
            lines = text.splitlines()
            total = len(lines)

            start = max(0, offset - 1)
            chunk = lines[start : start + limit]
            numbered = [f"{start + i + 1}\t{ln}" for i, ln in enumerate(chunk)]
            result = "\n".join(numbered)

            if total > start + limit:
                result += f"\n... ({total} lines total, showing {start+1}-{start+len(chunk)})"
            return OperationOutcome(result or "(empty file)")
        except Exception:  # noqa: BLE001
            # boundary: the agent gets an error string, not a traceback
            return OperationOutcome.failed("Error: tool operation failed", ToolErrorCode.TOOL_EXCEPTION)
