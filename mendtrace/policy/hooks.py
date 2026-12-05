"""Bounded declarative hook proposals; never runs repository scripts or Python callbacks."""
import json
import uuid

from ..llm import ToolCall
from ..tasks.spec import canonical_json, identifier


class TrustedHooks:
    def __init__(self):
        self._templates = {}

    def register(self, name, *, after_tool, tool, arguments):
        identifier(name)
        if name in self._templates or len(self._templates) >= 8:
            raise ValueError('duplicate or excessive controlled hook templates')
        if not isinstance(after_tool, str) or not after_tool or not isinstance(tool, str) or not tool:
            raise ValueError('explicit tool identities required')
        if not isinstance(arguments, dict) or any(not isinstance(key, str) for key in arguments):
            raise ValueError('hook proposals require JSON object arguments')
        self._templates[name] = (after_tool, tool, canonical_json(arguments))

    def proposals(self, completed_tool):
        return [(name, ToolCall(uuid.uuid4().hex, tool, json.loads(arguments)))
                for name, (trigger, tool, arguments) in self._templates.items() if trigger == completed_tool]
