"""File pattern matching."""

from pathlib import Path
from typing import ClassVar

from ..runtime.contracts import ToolErrorCode
from .base import OperationOutcome, StructuredTool


class GlobTool(StructuredTool):
    name = "glob"
    description = (
        "Find files matching a glob pattern. "
        "Supports ** for recursive matching (e.g. '**/*.py')."
    )
    parameters: ClassVar[dict] = {
        "type": "object",
        "properties": {
            "pattern": {
                "type": "string",
                "description": "Glob pattern, e.g. '**/*.py' or 'src/**/*.ts'",
            },
            "path": {
                "type": "string",
                "description": "Directory to search in (default: cwd)",
            },
        },
        "required": ["pattern"],
    }

    def _operate(self, pattern: str, path: str = ".") -> OperationOutcome:
        try:
            base = Path(path).expanduser().resolve()
            if not base.exists():
                return OperationOutcome.failed(f"Error: {path} not found")
            if not base.is_dir():
                return OperationOutcome.failed(f"Error: {path} is not a directory")

            hits = list(base.glob(pattern))
            # sort by mtime, newest first
            hits.sort(key=lambda p: p.stat().st_mtime if p.exists() else 0, reverse=True)

            total = len(hits)
            shown = hits[:100]
            lines = [str(h) for h in shown]
            result = "\n".join(lines)

            if total > 100:
                result += f"\n... ({total} matches, showing first 100)"
            return OperationOutcome(result or "No files matched.")
        except Exception:  # noqa: BLE001
            # boundary: the agent gets an error string, not a traceback
            return OperationOutcome.failed("Error: tool operation failed", ToolErrorCode.TOOL_EXCEPTION)
