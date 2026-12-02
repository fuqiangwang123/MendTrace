"""Offline deterministic provider attempts; no network or invented provider usage."""
import json
from pathlib import Path

from ..llm import LLMResponse, ToolCall
from ..tasks.spec import _unique_object, canonical_json
from .single import ModelProtocolError


class ScriptedModel:
    network_enabled = False

    def __init__(self, responses):
        if (not isinstance(responses, (list, tuple)) or not 1 <= len(responses) <= 256
                or any(not isinstance(response, LLMResponse) for response in responses)):
            raise ValueError('bounded explicit offline responses required')
        self.responses, self.calls = list(responses), 0

    def chat_once(self, *, messages, tools, model, max_output_tokens, timeout, on_token=None,
                  on_reasoning=None, cancelled=None):
        if cancelled and cancelled():
            raise ModelProtocolError('cancelled')
        if not self.responses:
            raise ModelProtocolError('scripted_responses_exhausted')
        response = self.responses.pop(0)
        if len(canonical_json(response.message).encode()) > max_output_tokens * 8:
            raise ModelProtocolError('scripted_output_exceeds_limit')
        self.calls += 1
        if on_token and response.content:
            on_token(response.content)
        return response

    @classmethod
    def from_file(cls, path):
        path = Path(path).absolute()
        from ..evidence.artifacts import checked_path
        checked_path(path)
        with path.open('rb') as stream:
            raw = stream.read(1024 * 1024 + 1)
        if len(raw) > 1024 * 1024:
            raise ValueError('offline script exceeds limit')
        try:
            data = json.loads(raw, object_pairs_hook=_unique_object)
            canonical_json(data)
            if set(data) != {'responses'} or not isinstance(data['responses'], list):
                raise ValueError
            responses = []
            for item in data['responses']:
                if not isinstance(item, dict) or set(item) - {'content', 'tool_calls'}:
                    raise ValueError
                if not isinstance(item.get('content', ''), str) or not isinstance(item.get('tool_calls', []), list):
                    raise TypeError
                calls = []
                for call in item.get('tool_calls', []):
                    if (set(call) != {'id', 'name', 'arguments'} or not isinstance(call['id'], str)
                            or not isinstance(call['name'], str) or not isinstance(call['arguments'], dict)):
                        raise ValueError
                    calls.append(ToolCall(**call))
                if len(calls) > 16:
                    raise ValueError
                responses.append(LLMResponse(content=item.get('content', ''), tool_calls=calls))
            return cls(responses)
        except (ValueError, TypeError, KeyError, RecursionError):
            raise ValueError('invalid bounded offline script') from None
