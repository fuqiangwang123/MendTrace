"""F001 integration with real file operations and scripted responses; no paid models."""
from types import SimpleNamespace
from typing import ClassVar
from unittest.mock import Mock

import pytest

from mendtrace.agent import Agent
from mendtrace.llm import LLM, LLMResponse, ToolCall
from mendtrace.runtime.contracts import ToolErrorCode, ToolStatus
from mendtrace.tools.base import Tool
from mendtrace.tools.edit import EditFileTool
from mendtrace.tools.read import ReadFileTool
from mendtrace.tools.write import WriteFileTool


def make_agent(tools):
    return Agent(llm=Mock(), tools=tools)


def test_actual_read_error_word_and_actual_edit_failure(tmp_path):
    path = tmp_path / "a.txt"
    path.write_text("Error is ordinary data", encoding="utf-8")
    agent = make_agent([ReadFileTool(), EditFileTool()])
    success = agent._exec_tool_result(ToolCall("r", "read_file", {"file_path": str(path)}))
    failure = agent._exec_tool_result(ToolCall("e", "edit_file", {
        "file_path": str(path), "old_string": "not present", "new_string": "x"}))
    assert success.status is ToolStatus.OK
    assert failure.status is ToolStatus.ERROR
    assert success.exit_code is None and failure.exit_code is None
    assert path.read_text() == "Error is ordinary data"


@pytest.mark.parametrize("arguments", [{"file_path": "x", "content": 2}, {},
                                      {"file_path": "x", "content": "x", "extra": 1}])
def test_invalid_write_does_not_execute(arguments, monkeypatch):
    tool = WriteFileTool()
    agent = make_agent([tool])
    spy = Mock()
    monkeypatch.setattr(tool, "_operate", spy)
    result = agent._exec_tool_result(ToolCall("x", "write_file", arguments))
    assert result.error_code is ToolErrorCode.INVALID_ARGUMENTS
    spy.assert_not_called()


def test_invalid_offset_cannot_read(tmp_path, monkeypatch):
    tool = ReadFileTool()
    agent = make_agent([tool])
    with monkeypatch.context() as patcher:
        patcher.setattr(tool, "_operate", Mock(side_effect=AssertionError("must not execute")))
        for index, offset in enumerate([True, -1, 0, "1"]):
            result = agent._exec_tool_result(ToolCall(str(index), "read_file", {"file_path": str(tmp_path), "offset": offset}))
            assert result.error_code is ToolErrorCode.INVALID_ARGUMENTS


def test_legacy_unknown_internal_typeerror_and_schema_registration():
    class Legacy(Tool):
        name, description = "legacy", "test"
        parameters: ClassVar[dict] = {"type": "object"}

        def execute(self, fail=False):
            if fail:
                raise TypeError("PRIVATE_TEST_VALUE")
            return "success!"

    agent = make_agent([Legacy()])
    assert agent._exec_tool_result(ToolCall("a", "legacy", {})).status is ToolStatus.UNKNOWN
    failure = agent._exec_tool_result(ToolCall("b", "legacy", {"fail": True}))
    assert failure.error_code is ToolErrorCode.TOOL_EXCEPTION
    assert "PRIVATE_TEST_VALUE" not in failure.summary
    with pytest.raises(ValueError):
        make_agent([Legacy(), Legacy()])


@pytest.mark.parametrize("raw", ['{"file_path":', '[]', 'null', '', '{"x":NaN}', '{"x":1,"x":2}'])
def test_stream_bad_json_is_retained_and_never_executes(raw, monkeypatch):
    delta = SimpleNamespace(content=None, tool_calls=[SimpleNamespace(index=0, id="x", function=SimpleNamespace(
        name="write_file", arguments=raw))])
    llm = LLM.__new__(LLM)
    import threading
    llm._usage_lock = threading.Lock()
    llm.total_prompt_tokens = llm.total_completion_tokens = 0
    response = llm._drain([SimpleNamespace(choices=[SimpleNamespace(delta=delta)], usage=None)], None, None)
    call = response.tool_calls[0]
    assert call.parse_error
    assert response.message["tool_calls"][0]["function"]["arguments"] == raw
    tool = WriteFileTool()
    spy = Mock()
    monkeypatch.setattr(tool, "_operate", spy)
    assert make_agent([tool])._exec_tool_result(call).error_code is ToolErrorCode.INVALID_ARGUMENTS
    spy.assert_not_called()


def test_scripted_parallel_calls_keep_identity_and_real_results(tmp_path):
    tools = [WriteFileTool(), ReadFileTool()]
    path = tmp_path / "file.txt"
    llm = Mock()
    llm.chat.side_effect = [LLMResponse(tool_calls=[ToolCall("w", "write_file", {"file_path": str(path), "content": "Error"})]),
                            LLMResponse(tool_calls=[ToolCall("r1", "read_file", {"file_path": str(path)}),
                                                    ToolCall("r2", "read_file", {"file_path": str(path)})]),
                            LLMResponse(content="done")]
    agent = Agent(llm, tools=tools)
    assert agent.chat("scripted test") == "done"
    assert [message["tool_call_id"] for message in agent.messages if message["role"] == "tool"] == ["w", "r1", "r2"]
    assert all(result.status is ToolStatus.OK for result in agent.tool_results.values())
    assert all(result.tool_call_id == key for key, result in agent.tool_results.items())


def test_reused_batch_ids_rejected_before_any_execution(tmp_path):
    llm = Mock()
    llm.chat.return_value = LLMResponse(tool_calls=[ToolCall("same", "write_file", {}), ToolCall("same", "write_file", {})])
    agent = Agent(llm, tools=[WriteFileTool()])
    with pytest.raises(ValueError, match="identities"):
        agent.chat("test")
    assert not agent.tool_results
    assert all(message["role"] != "assistant" for message in agent.messages)


def test_direct_structured_call_rejects_invalid_arguments_and_identity_before_writing(tmp_path):
    tool = WriteFileTool()
    path = tmp_path / "never-written"
    result = tool.execute_result({"tool_call_id": "invalid-args"}, file_path=str(path), content="x", extra=1)
    assert result.error_code is ToolErrorCode.INVALID_ARGUMENTS
    assert not path.exists()
    with pytest.raises(ValueError):
        tool.execute_result({"tool_call_id": ""}, file_path=str(path), content="x")
    assert not path.exists()


def test_hook_and_plan_denials_have_structured_identity(tmp_path):
    tool = WriteFileTool()
    agent = make_agent([tool])
    agent.plan_mode = True
    call = ToolCall("denied", "write_file", {"file_path": str(tmp_path / "no"), "content": "x"})
    text = agent._exec_tools_parallel([call])[0]
    assert "Plan mode" in text
    assert agent.tool_results["denied"].status is ToolStatus.DENIED
    assert not (tmp_path / "no").exists()


def test_restore_does_not_replay_historical_tool_id():
    agent = make_agent([WriteFileTool()])
    agent.messages = [{"role": "tool", "tool_call_id": "old", "content": "already executed"}]
    agent.llm.chat.return_value = LLMResponse(tool_calls=[ToolCall("old", "write_file", {})])
    with pytest.raises(ValueError, match="identities"):
        agent.chat("resume")
    assert not agent.tool_results


def test_mismatched_override_result_cannot_corrupt_call_identity():
    from mendtrace.runtime.contracts import ToolResult
    tool = WriteFileTool()
    tool.execute_result = Mock(return_value=ToolResult(tool_call_id="wrong", tool_name="write_file"))
    agent = make_agent([tool])
    result = agent._exec_tool_result(ToolCall("right", "write_file", {"file_path": "unused", "content": "x"}))
    assert result.tool_call_id == "right" and result.error_code is ToolErrorCode.TOOL_EXCEPTION
    assert "wrong" not in agent.tool_results
