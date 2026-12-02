"""Trusted HOME aliases work while application state links remain rejected."""
import os
import subprocess
from pathlib import Path

import pytest

from mendtrace.evidence.artifacts import EvidenceError, checked_path
from mendtrace.paths import state_home


def directory_alias(link, target):
    if os.name == 'nt':
        result = subprocess.run(['cmd', '/c', 'mklink', '/J', str(link), str(target)],
                                capture_output=True, timeout=15, check=False,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        assert result.returncode == 0, 'temporary directory junction creation failed'
    else:
        link.symlink_to(target, target_is_directory=True)


def test_real_home_alias_is_canonicalized_before_creating_application_paths(tmp_path, monkeypatch):
    real_home = tmp_path / 'real-home'
    real_home.mkdir()
    alias = tmp_path / 'home-alias'
    directory_alias(alias, real_home)
    monkeypatch.delenv('MENDTRACE_HOME', raising=False)
    monkeypatch.setattr(Path, 'home', classmethod(lambda cls: alias))
    actual = state_home()
    assert actual == real_home.resolve() / '.mendtrace'
    assert checked_path(actual / 'sessions') == real_home.resolve() / '.mendtrace/sessions'
    assert not actual.exists()  # Resolving trusted configuration does not create state.


@pytest.mark.parametrize('level', ['.mendtrace', 'sessions'])
def test_application_state_link_is_still_rejected_after_home_normalization(tmp_path, monkeypatch, level):
    home, outside = tmp_path / 'home', tmp_path / 'outside'
    home.mkdir()
    outside.mkdir()
    root = home / '.mendtrace'
    if level == 'sessions':
        root.mkdir()
    directory_alias(root if level == '.mendtrace' else root / 'sessions', outside)
    monkeypatch.delenv('MENDTRACE_HOME', raising=False)
    monkeypatch.setattr(Path, 'home', classmethod(lambda cls: home))
    with pytest.raises(EvidenceError):
        checked_path(state_home() / 'sessions' / 'controlled.json')
    assert not list(outside.iterdir())
