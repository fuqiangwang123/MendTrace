"""Behavioral regression tests for G0's public identity and isolation."""
import os
import subprocess
import sys
import sysconfig

import pytest

from mendtrace import Config, cli
from mendtrace.paths import state_home


def test_new_settings_override_legacy_and_provider(monkeypatch):
    for prefix, value in [("MENDTRACE", "new"), ("CORECODER", "legacy")]:
        monkeypatch.setenv(f"{prefix}_API_KEY", value)
        monkeypatch.setenv(f"{prefix}_BASE_URL", value)
        monkeypatch.setenv(f"{prefix}_MODEL", value)
    monkeypatch.setenv("OPENAI_API_KEY", "provider")
    monkeypatch.setenv("OPENAI_BASE_URL", "provider")
    config = Config.from_env()
    assert (config.api_key, config.base_url, config.model) == ("new", "new", "new")
    for suffix in ["API_KEY", "BASE_URL", "MODEL"]:
        monkeypatch.delenv(f"MENDTRACE_{suffix}")
    config = Config.from_env()
    assert (config.api_key, config.base_url, config.model) == ("legacy", "legacy", "legacy")
    monkeypatch.delenv("CORECODER_API_KEY")
    assert Config.from_env().api_key == "provider"


@pytest.mark.parametrize("arguments", [["--version"], ["chat", "--version"]])
def test_explicit_argv_keeps_process_arguments(arguments, monkeypatch, capsys):
    original = ["embedding", "unrelated-argument"]
    monkeypatch.setattr(sys, "argv", original)
    with pytest.raises(SystemExit) as result:
        cli.main(arguments)
    assert result.value.code == 0
    assert capsys.readouterr().out.strip() == "mendtrace 0.1.0"
    assert sys.argv is original


def test_module_and_console_share_help(tmp_path):
    from pathlib import Path
    console = Path(sysconfig.get_path("scripts")) / ("mendtrace.exe" if os.name == "nt" else "mendtrace")
    module = subprocess.run([sys.executable, "-m", "mendtrace", "--help"], cwd=tmp_path, capture_output=True, text=True, check=True)
    installed = subprocess.run([str(console), "--help"], cwd=tmp_path, capture_output=True, text=True, check=True)
    assert module.stdout == installed.stdout


def test_console_help_uses_scripts_directory_outside_interpreter_directory(tmp_path, monkeypatch):
    """Windows system Python puts entry points in Scripts, unlike its python.exe."""
    scripts = tmp_path / "Scripts"
    calls = []
    monkeypatch.setattr(sysconfig, "get_path", lambda name: str(scripts) if name == "scripts" else None)

    def run(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, stdout="same help\n", stderr="")

    monkeypatch.setattr(subprocess, "run", run)
    test_module_and_console_share_help(tmp_path)
    executable = "mendtrace.exe" if os.name == "nt" else "mendtrace"
    assert calls[1][0] == str(scripts / executable)


def test_state_override_and_default_do_not_use_old_product(monkeypatch, tmp_path):
    monkeypatch.setenv("MENDTRACE_HOME", str(tmp_path / "custom"))
    assert state_home() == (tmp_path / "custom").resolve()
    monkeypatch.delenv("MENDTRACE_HOME")
    from pathlib import Path
    assert state_home() == Path.home().resolve() / ".mendtrace"


def test_all_import_time_stores_respect_override(tmp_path):
    env = os.environ.copy()
    env["MENDTRACE_HOME"] = str(tmp_path / "state")
    script = """
from mendtrace.paths import state_home
from mendtrace import session, checkpoints, permissions, hooks, mcp, llm
assert session.SESSIONS_DIR == state_home() / 'sessions'
assert checkpoints.CHECKPOINTS_FILE == state_home() / 'checkpoints.json'
assert permissions.DEFAULT_STORE == state_home() / 'permissions.json'
assert hooks.HOOKS_FILE == state_home() / 'hooks.json'
assert mcp.CONFIG_FILE == state_home() / 'mcp.json'
assert llm.PRICING_FILE == state_home() / 'pricing.json'
"""
    subprocess.run([sys.executable, "-c", script], cwd=tmp_path, env=env, check=True)
