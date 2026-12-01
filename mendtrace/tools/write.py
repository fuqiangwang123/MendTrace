"""File creation / overwrite."""

from pathlib import Path
from typing import ClassVar

from ..checkpoints import record as _record_checkpoint
from ..checkpoints import wrote as _record_write
from ..runtime.contracts import ToolErrorCode
from .base import OperationOutcome, StructuredTool
from .edit import _changed_files


class WriteFileTool(StructuredTool):
    name = "write_file"
    description = (
        "Create a new file or completely overwrite an existing one. "
        "For small edits to existing files, prefer edit_file instead."
    )
    parameters: ClassVar[dict] = {
        "type": "object",
        "properties": {
            "file_path": {
                "type": "string",
                "description": "Path for the file",
            },
            "content": {
                "type": "string",
                "description": "Full file content to write",
            },
        },
        "required": ["file_path", "content"],
    }

    def _operate(self, file_path: str, content: str) -> OperationOutcome:
        from .base import FILE_MUTATION_LOCK

        try:
            with FILE_MUTATION_LOCK:
                p = Path(file_path).expanduser().resolve()
                p.parent.mkdir(parents=True, exist_ok=True)
                _record_checkpoint(p)
                p.write_text(content, encoding="utf-8")
                _record_write(p, p.read_bytes())
                _changed_files.add(str(p))
            n_lines = content.count("\n") + (1 if content and not content.endswith("\n") else 0)
            return OperationOutcome(f"Wrote {n_lines} lines to {file_path}")
        except Exception:  # noqa: BLE001
            # boundary: the agent gets an error string, not a traceback
            return OperationOutcome.failed("Error: tool operation failed", ToolErrorCode.TOOL_EXCEPTION)
