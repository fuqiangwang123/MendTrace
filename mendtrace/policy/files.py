"""Controlled file writes reuse F002 hash/EOL/undo semantics, not host text defaults."""
import time
from pathlib import Path

from ..repository.editing import TextChange, apply_changes
from ..repository.git import RepositoryError
from ..runtime.contracts import ToolErrorCode, ToolResult, ToolStatus
from ..tools.base import Tool, call_identity


class GuardedFileTool(Tool):
    def __init__(self, original, handle):
        self.original = original
        self.handle = handle
        self.name, self.description, self.parameters = original.name, original.description, original.parameters

    @property
    def argument_signature(self):
        return self.original.argument_signature

    def execute(self, **kwargs):
        raise ValueError('controlled writes require dispatcher identity and preconditions')

    def execute_result(self, context=None, /, **kwargs):
        identity = call_identity(context)
        ToolResult(tool_name=self.name, **identity)
        if not isinstance(context, dict) or 'expected_sha256' not in context:
            raise ValueError('approved precondition missing')
        arguments = self._validate_call(kwargs).arguments
        name = Path(arguments['file_path']).relative_to(self.handle.checkout).as_posix()
        change = TextChange(name, context['expected_sha256'], arguments.get('old_string'),
                            arguments['content'] if self.name == 'write_file' else arguments['new_string'])
        started = time.monotonic()
        try:
            token = apply_changes(self.handle, [change])
            return ToolResult(tool_name=self.name, **identity, status=ToolStatus.OK,
                              summary=f'Applied {self.name}; owned edit receipt {token}',
                              duration_ms=(time.monotonic() - started) * 1000)
        except RepositoryError:
            return ToolResult(tool_name=self.name, **identity, status=ToolStatus.ERROR,
                              error_code=ToolErrorCode.OPERATION_FAILED, summary='guarded_file_precondition_failed')
