"""F001.4: preserve invalid wire arguments without silently executing empty args."""
import threading
from types import SimpleNamespace

import pytest

from mendtrace.llm import LLM, LLMResponse, ToolCall


@pytest.mark.parametrize("raw", ['{"path":', '', '[]', 'null', '{"x":NaN}', '{"x":1,"x":2}'])
def test_invalid_stream_arguments_retain_raw_wire_input(raw):
    llm = LLM.__new__(LLM)
    llm._usage_lock = threading.Lock()
    llm.total_prompt_tokens = llm.total_completion_tokens = 0
    tool = SimpleNamespace(index=0, id="call", function=SimpleNamespace(name="read_file", arguments=raw))
    response = llm._drain([SimpleNamespace(usage=None, choices=[SimpleNamespace(
        delta=SimpleNamespace(content=None, tool_calls=[tool]))])], None, None)
    assert response.tool_calls[0].parse_error is not None
    assert response.tool_calls[0].arguments == {}
    assert response.message["tool_calls"][0]["function"]["arguments"] == raw


def test_valid_legacy_tool_call_constructor_and_message_remain_compatible():
    call = ToolCall("call", "read_file", {"file_path": "example.txt"})
    assert call.parse_error is None and call.raw_arguments is None
    assert LLMResponse(tool_calls=[call]).message["tool_calls"][0]["function"]["arguments"] == '{"file_path": "example.txt"}'
