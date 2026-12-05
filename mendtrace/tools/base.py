"""Base class for all tools."""

import threading
import time
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass

from ..runtime.contracts import ToolErrorCode, ToolResult, ToolStatus
from ..runtime.rendering import render_tool_result
from ..runtime.validation import ArgumentsError, SchemaRegistry

# File-mutating tools (write_file/edit_file) serialize on this, so a parallel
# batch can't interleave read-modify-write on the same file and lose an edit.
FILE_MUTATION_LOCK = threading.RLock()


class Tool(ABC):
    """Minimal tool interface. Subclass this to add new capabilities."""

    name: str
    description: str
    @property
    def parameters(self) -> dict:
        """Tool schemas may be class constants or per-instance MCP metadata."""
        return self._parameters

    @parameters.setter
    def parameters(self, value: dict) -> None:
        self._parameters = value

    @abstractmethod
    def execute(self, *args, **kwargs) -> str:
        """Run the tool and return a text result."""
        ...

    def schema(self) -> dict:
        """OpenAI function-calling schema."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

    @property
    def argument_signature(self):
        return self.execute

    def execute_result(self, context=None, /, **kwargs) -> ToolResult:
        """Legacy adapters cannot assert success based on their text output."""
        identity = call_identity(context)
        ToolResult(tool_name=self.name, **identity)  # Validate identity before any side effect.
        validated = self._validate_call(kwargs)
        start = time.monotonic()
        output = self.execute(**validated.arguments)
        return ToolResult(tool_name=self.name, **identity, status=ToolStatus.UNKNOWN,
                          error_code=ToolErrorCode.LEGACY_UNSTRUCTURED, summary=output,
                          duration_ms=(time.monotonic() - start) * 1000)

    def _validate_call(self, arguments):
        registry = SchemaRegistry()
        registry.register(self.name, self.parameters, self.argument_signature)
        return registry.validate(self.name, arguments)


def call_identity(context=None) -> dict:
    """Only known identity fields cross the tool boundary."""
    if context is None:
        context = {}
    if not isinstance(context, dict):
        raise TypeError("tool identity context must be an object")
    return {"tool_call_id": context["tool_call_id"] if "tool_call_id" in context else uuid.uuid4().hex,
            "task_id": context.get("task_id"), "action_id": context.get("action_id")}


@dataclass(frozen=True)
class OperationOutcome:
    summary: str
    status: ToolStatus = ToolStatus.OK
    error_code: ToolErrorCode | None = None

    @classmethod
    def failed(cls, summary, code=ToolErrorCode.OPERATION_FAILED):
        return cls(summary, ToolStatus.ERROR, code)


class StructuredTool(Tool):
    """Both public paths share _operate; execution facts are explicit at each return."""

    @abstractmethod
    def _operate(self, *args, **kwargs) -> OperationOutcome:
        ...

    @property
    def argument_signature(self):
        return self._operate

    def execute(self, *args, **kwargs) -> str:
        # Legacy direct calls retain the original algorithm's input semantics.
        return render_tool_result(self._operate(*args, **kwargs))

    def execute_result(self, context=None, /, **kwargs) -> ToolResult:
        identity = call_identity(context)
        ToolResult(tool_name=self.name, **identity)
        start = time.monotonic()
        try:
            validated = self._validate_call(kwargs)
        except ArgumentsError:
            return ToolResult(tool_name=self.name, **identity, status=ToolStatus.ERROR,
                              error_code=ToolErrorCode.INVALID_ARGUMENTS, summary=f"Error: bad arguments for {self.name}")
        try:
            outcome = self._operate(**validated.arguments)
        except Exception:  # noqa: BLE001
            return ToolResult(tool_name=self.name, **identity, status=ToolStatus.ERROR,
                              error_code=ToolErrorCode.TOOL_EXCEPTION, summary=f"Error executing {self.name}: tool failed")
        return ToolResult(tool_name=self.name, **identity, status=outcome.status,
                          error_code=outcome.error_code, summary=outcome.summary,
                          duration_ms=(time.monotonic() - start) * 1000)
