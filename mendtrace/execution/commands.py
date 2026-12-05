"""A model selects only a fixed registered command ID, never argv or shell text."""

from typing import ClassVar

from ..policy.paths import PolicyDenied
from ..tools.base import Tool


class RunCommandTool(Tool):
    name = 'run_command'
    description = 'Run one explicitly registered command by ID in the controlled Docker environment.'
    parameters: ClassVar[dict] = {'type': 'object', 'properties': {'command_id': {'type': 'string', 'minLength': 1}},
                                 'required': ['command_id'], 'additionalProperties': False}

    def execute(self, command_id: str):
        raise PolicyDenied('registered_commands_require_controlled_backend')


class BackendTool(Tool):
    def __init__(self, original, backend):
        self.original, self.backend = original, backend
        self.name, self.description, self.parameters = original.name, original.description, original.parameters

    @property
    def argument_signature(self):
        return self.original.argument_signature

    def execute(self, **kwargs):
        raise PolicyDenied('controlled_backend_requires_dispatcher_identity')

    def execute_result(self, context=None, /, **kwargs):
        return self.backend.invoke(self.name, context, kwargs)
