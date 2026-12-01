"""F001.3: one operation algorithm supports text and explicit execution facts."""
from typing import ClassVar

import pytest

from mendtrace.runtime.contracts import ToolErrorCode, ToolStatus
from mendtrace.tools.base import OperationOutcome, StructuredTool, Tool
from mendtrace.tools.edit import EditFileTool
from mendtrace.tools.glob_tool import GlobTool
from mendtrace.tools.grep import GrepTool
from mendtrace.tools.read import ReadFileTool
from mendtrace.tools.todo import TodoWriteTool
from mendtrace.tools.write import WriteFileTool


def test_native_read_write_edit_share_text_and_structured_operations(tmp_path):
    path = tmp_path / "content.txt"
    writer = WriteFileTool()
    result = writer.execute_result({"tool_call_id": "write", "task_id": "task"}, file_path=str(path), content="Error is data\n")
    assert result.status is ToolStatus.OK and result.task_id == "task" and result.exit_code is None
    reader = ReadFileTool()
    result = reader.execute_result({"tool_call_id": "read"}, file_path=str(path))
    assert result.status is ToolStatus.OK and result.summary == reader.execute(file_path=str(path))
    failed = EditFileTool().execute_result({"tool_call_id": "edit"}, file_path=str(path), old_string="absent", new_string="new")
    assert failed.status is ToolStatus.ERROR and path.read_text() == "Error is data\n"


def test_error_state_does_not_depend_on_error_prefix():
    class Failing(StructuredTool):
        name, description = "failure", "explicit result"
        parameters: ClassVar[dict] = {"type": "object"}

        def _operate(self):
            return OperationOutcome.failed("No match")

    tool = Failing()
    assert tool.execute() == "No match"
    assert tool.execute_result().status is ToolStatus.ERROR


@pytest.mark.parametrize("tool,arguments", [(GlobTool(), {"pattern": "*", "path": "missing-directory"}),
                                           (GrepTool(), {"pattern": "["}),
                                           (TodoWriteTool(), {"tasks": [{"content": "", "status": "done"}]})])
def test_native_operation_failures_are_explicit(tool, arguments):
    result = tool.execute_result(**arguments)
    assert result.status is ToolStatus.ERROR
    assert result.error_code in {ToolErrorCode.INVALID_ARGUMENTS, ToolErrorCode.OPERATION_FAILED}


def test_legacy_context_argument_is_separate_from_execution_identity():
    class Legacy(Tool):
        name, description = "legacy", "context argument"
        parameters: ClassVar[dict] = {"type": "object", "properties": {"context": {"type": "string"}}}

        def execute(self, context):
            return context

    result = Legacy().execute_result({"tool_call_id": "call"}, context="success")
    assert result.summary == "success" and result.tool_call_id == "call"
    assert result.status is ToolStatus.UNKNOWN and result.exit_code is None
