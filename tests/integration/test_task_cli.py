"""Offline CLI lifecycle and fail-closed admission, without model configuration."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from mendtrace import cli
from mendtrace.tasks.spec import digest


def test_cli_complete_task_lifecycle_without_config_or_chdir(owned_workspace, tmp_path, monkeypatch, capsys):
    source, spec, original = owned_workspace
    monkeypatch.setattr(cli.Config, "from_env", lambda: pytest.fail("task command loaded model configuration"))
    cwd = Path.cwd()
    task = spec.to_dict()
    task["task_id"] = "cli-owned"
    path = tmp_path / "task.json"
    path.write_text(json.dumps(task), encoding="utf-8")
    profiles = tmp_path / "trusted-profiles.json"
    profiles.write_text(json.dumps({"execution": ["exec"], "verification": ["verify"]}), encoding="utf-8")

    def call(*arguments):
        cli.main(["task", *map(str, arguments)])
        return json.loads(capsys.readouterr().out.strip().splitlines()[-1])

    assert call("inspect", "--repo", source, "--commit", spec.base_commit)["repository_id"] == spec.repository_id
    assert call("validate", "--spec", path)["profiles_resolved"] is False
    assert call("validate", "--spec", path, "--profiles", profiles)["profiles_resolved"] is True
    created = call("create", "--repo", source, "--spec", path, "--profiles", profiles, "--managed-root", original.manager_root)
    assert created["base_commit"] == spec.base_commit and created["execution_started"] is False
    checkout = Path(created["checkout"])
    assert checkout != original.checkout
    common = ("--task-id", "cli-owned", "--managed-root", original.manager_root)
    assert call("show", *common)["state"] == "ACTIVE"
    before = (checkout / "src/app.py").read_bytes()
    (checkout / "src/app.py").write_bytes(b"value = 42\n")
    artifact = call("export", *common, "--preview")
    assert artifact["changed_paths"] == ["src/app.py"]
    assert digest(Path(artifact["path"]).read_bytes()) == artifact["sha256"]
    with pytest.raises(SystemExit) as error:
        call("cleanup", *common)
    assert error.value.code == 2
    assert (checkout / "src/app.py").read_bytes() == b"value = 42\n"
    capsys.readouterr()
    (checkout / "src/app.py").write_bytes(before)
    assert call("cleanup", *common)["state"] == "CLEANED"
    assert call("show", *common)["state"] == "CLEANED"
    assert Path(artifact["path"]).is_file() and not checkout.exists()
    assert (source / "src/app.py").read_bytes() == before and Path.cwd() == cwd


def test_cli_unregistered_profile_and_invalid_input_cannot_reserve_workspace(owned_workspace, tmp_path, capsys):
    source, spec, handle = owned_workspace
    path = tmp_path / "task.json"
    task = spec.to_dict()
    task["task_id"] = "refused"
    path.write_text(json.dumps(task), encoding="utf-8")
    profiles = tmp_path / "profiles.json"
    profiles.write_text('{"execution":[],"verification":[]}', encoding="utf-8")
    with pytest.raises(SystemExit) as error:
        cli.main(["task", "create", "--spec", str(path), "--repo", str(source), "--profiles", str(profiles),
                  "--managed-root", str(handle.manager_root)])
    assert error.value.code == 2 and not (handle.manager_root / "refused").exists()
    assert "unregistered" in capsys.readouterr().out
    result = subprocess.run([sys.executable, "-m", "mendtrace", "task", "validate", "--spec", str(path)],
                            cwd=Path(__file__).resolve().parents[2], capture_output=True, check=False)
    assert result.returncode == 0 and json.loads(result.stdout)["base_commit"] == spec.base_commit
    path.write_text('{"task_id":"private-placeholder-value"}', encoding="utf-8")
    with pytest.raises(SystemExit):
        cli.main(["task", "validate", "--spec", str(path)])
    assert "private-placeholder-value" not in capsys.readouterr().out
