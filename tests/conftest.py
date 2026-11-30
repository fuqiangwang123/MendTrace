"""Shared pytest fixtures and helpers."""

import atexit
import os
import tempfile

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
