"""Configuration diagnostics must not disclose credentials."""
import pytest

from mendtrace.config import Config, ControlledConfig


@pytest.mark.parametrize('config_type', [Config, ControlledConfig])
def test_configuration_repr_excludes_credential(config_type):
    credential = 'fake-audit-credential-never-use'
    config = config_type(api_key=credential)
    assert config.api_key == credential
    assert credential not in repr(config)
    assert 'api_key=' not in repr(config)
