"""Shared pytest fixtures and helpers."""

import atexit
import os
import tempfile
import uuid

import pytest

_test_home = tempfile.TemporaryDirectory(prefix="mendtrace-pytest-home-")
atexit.register(_test_home.cleanup)
for _key in tuple(os.environ):
    if _key.startswith(("MENDTRACE_", "CORECODER_")) and _key not in {"MENDTRACE_LIVE_SMOKE", "MENDTRACE_SMOKE_MODEL"}:
        os.environ.pop(_key, None)
    if not os.getenv("MENDTRACE_LIVE_SMOKE") and _key in {"OPENAI_API_KEY", "DEEPSEEK_API_KEY", "OPENAI_BASE_URL"}:
        os.environ.pop(_key, None)
os.environ.update(HOME=_test_home.name, USERPROFILE=_test_home.name, COLUMNS="200")

from mendtrace import Config, checkpoints, cli
from mendtrace import llm as llm_module
from mendtrace.tools import ALL_TOOLS


def pytest_addoption(parser):
    parser.addoption('--docker-image-id', default=None)
    parser.addoption('--docker-endpoint', default=None)
    parser.addoption('--docker-executable', default=None)
    parser.addoption('--require-docker', action='store_true', default=False)


@pytest.fixture
def docker_image(request):
    image = request.config.getoption('--docker-image-id')
    if not image:
        if request.config.getoption('--require-docker'):
            pytest.fail('designated Docker acceptance requires an explicit immutable image ID')
        pytest.skip('opt-in Docker acceptance; not evidence of isolation')
    return image


@pytest.fixture
def docker_cli(request, docker_image):
    from mendtrace.execution.doctor import DockerCLI
    return DockerCLI(executable=request.config.getoption('--docker-executable'),
                     endpoint=request.config.getoption('--docker-endpoint'))


@pytest.fixture
def docker_evaluation_root(tmp_path_factory):
    """Use the selected temp root, not checkout depth, for Desktop bind mounts.

    A short --basetemp remains necessary on Windows. Preserve files for failure
    inspection; never shorten a test by dropping any evidence assertion.
    """
    return tmp_path_factory.getbasetemp() / ('eval-' + uuid.uuid4().hex[:8])


@pytest.fixture(autouse=True)
def _checkpoints_isolated(tmp_path, monkeypatch):
    """Checkpoint persistence must never touch the real ~/.mendtrace."""
    monkeypatch.setattr(checkpoints, "CHECKPOINTS_FILE", tmp_path / "checkpoints.json")
    checkpoints.clear()
    yield
    checkpoints.clear()


@pytest.fixture(autouse=True)
def _pricing_isolated(tmp_path, monkeypatch):
    """Cost estimates must never read the real ~/.mendtrace/pricing.json."""
    monkeypatch.setattr(llm_module, "PRICING_FILE", tmp_path / "pricing.json")


def get_tool(name: str):
    """Look up a tool by name."""
    for t in ALL_TOOLS:
        if t.name == name:
            return t
    return None


def repl_with(monkeypatch, agent, inputs, config=None):
    """Drive the real REPL with a scripted list of inputs. Returns the config in use."""
    it = iter(inputs)
    monkeypatch.setattr(cli, "pt_prompt", lambda *a, **k: next(it))
    config = config or Config.from_env()
    cli._repl(agent, config)
    return config


@pytest.fixture(autouse=True)
def _dotenv_isolated(monkeypatch):
    """Never load a user's .env while running deterministic tests."""
    monkeypatch.setattr("mendtrace.config._load_dotenv", lambda: None)
