"""Offline script loading cannot execute code or invent provider usage/cost."""
import json

import pytest

from mendtrace.models.scripted import ScriptedModel
from mendtrace.models.single import ModelProtocolError


def test_explicit_offline_data_produces_one_unknown_usage_attempt(tmp_path):
    path = tmp_path / 'script.json'
    path.write_text(json.dumps({'responses': [{'content': 'candidate only', 'tool_calls': []}]}))
    provider = ScriptedModel.from_file(path)
    result = provider.chat_once(messages=[], tools=[], model='offline', max_output_tokens=100, timeout=1)
    assert provider.network_enabled is False and provider.calls == 1 and result.usage_known is False
    with pytest.raises(ModelProtocolError, match='exhausted'):
        provider.chat_once(messages=[], tools=[], model='offline', max_output_tokens=100, timeout=1)


@pytest.mark.parametrize('data', [{'responses': [{'content': 'x', 'reasoning_content': 'private'}]},
                                 {'responses': [{'content': 'x', 'usage_known': True}]},
                                 {'responses': [{'tool_calls': [{'id': 'x', 'name': 'bash', 'arguments': 'bad'}]}]},
                                 {'responses': []}, {'responses': [{'content': False}]}, []])
def test_invalid_or_claimed_provider_metadata_rejected(tmp_path, data):
    path = tmp_path / 'script.json'
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        ScriptedModel.from_file(path)
