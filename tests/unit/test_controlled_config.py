"""Controlled configuration never discovers target .env or exposes credentials in repr."""
from dataclasses import replace

import pytest

from mendtrace.config import Config, ControlledConfig


def test_explicit_non_thinking_setting_is_opt_in_and_shared_by_chat(monkeypatch):
    assert ControlledConfig.from_env(environ={}).thinking_mode is None
    config = ControlledConfig.from_env(environ={'MENDTRACE_THINKING_MODE': 'disabled'})
    assert config.thinking_mode == 'disabled' and 'MENDTRACE_THINKING_MODE' in config.source_names
    monkeypatch.setenv('MENDTRACE_THINKING_MODE', 'disabled')
    assert Config.from_env().thinking_mode == 'disabled'
    with pytest.raises(ValueError):
        ControlledConfig.from_env(environ={'MENDTRACE_THINKING_MODE': 'enabled'})
    with pytest.raises(ValueError):
        Config(thinking_mode='enabled')


def test_target_parent_env_is_not_discovered(tmp_path, monkeypatch):
    (tmp_path / '.env').write_text('MENDTRACE_MODEL=untrusted\nMENDTRACE_API_KEY=untrusted-fixture\n')
    target = tmp_path / 'target'
    target.mkdir()
    monkeypatch.chdir(target)
    config = ControlledConfig.from_env(environ={})
    assert config.model == 'gpt-5.5' and config.api_key == '' and config.source_names == ()


def test_explicit_file_process_env_and_overrides_have_clear_precedence(tmp_path):
    path = tmp_path / 'trusted.env'
    path.write_text('MENDTRACE_MODEL=file\nMENDTRACE_API_KEY=fixture-credential\nMENDTRACE_BASE_URL=http://localhost:8000/v1\n')
    config = ControlledConfig.from_env(env_file=path, environ={'MENDTRACE_MODEL': 'process', 'CORECODER_MODEL': 'ignored'},
                                       overrides={'model': 'explicit'})
    assert config.model == 'explicit' and config.api_key == 'fixture-credential'
    assert config.base_url == 'http://localhost:8000/v1'
    assert 'fixture-credential' not in repr(config) and 'MENDTRACE_API_KEY' in config.source_names


def test_environment_interpolation_does_not_collect_unrelated_private_values(tmp_path):
    path = tmp_path / 'trusted.env'
    path.write_text('MENDTRACE_MODEL=${PRIVATE_UNRELATED}\n')
    config = ControlledConfig.from_env(env_file=path, environ={'PRIVATE_UNRELATED': 'private-fixture'})
    assert config.model == '${PRIVATE_UNRELATED}' and 'private-fixture' not in repr(config)


@pytest.mark.parametrize('field,value', [('base_url', 'https://user:password@example.invalid/v1'),
                                      ('base_url', 'https://example.invalid/v1?token=fixture'),
                                      ('max_context_tokens', True), ('provider', 'unknown'), ('fallback_models', 'arbitrary')])
def test_invalid_or_secret_bearing_configuration_fails_closed(field, value):
    with pytest.raises(ValueError):
        replace(ControlledConfig(), **{field: value})


def test_invalid_numeric_config_error_does_not_echo_its_value():
    with pytest.raises(ValueError) as raised:
        ControlledConfig.from_env(environ={'MENDTRACE_MAX_CONTEXT': 'private-fixture'})
    assert 'private-fixture' not in str(raised.value)
