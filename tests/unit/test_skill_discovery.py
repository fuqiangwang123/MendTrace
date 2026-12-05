"""Explicit source discovery with no body injection or filesystem side effects."""
import os
from pathlib import Path

import pytest

from mendtrace.skills.discovery import discover_skills, read_bounded
from mendtrace.skills.models import SkillError


def make_skill(root, name='diagnose', body='UNSELECTED_BODY'):
    path = root / name / 'SKILL.md'
    path.parent.mkdir(parents=True)
    path.write_text(f'---\nname: {name}\ndescription: inspect errors\n---\n{body}', encoding='utf-8')
    return path


def test_registered_sources_are_qualified_deterministic_metadata_only(tmp_path):
    user, project = tmp_path / 'user', tmp_path / 'project'
    make_skill(user)
    make_skill(project)
    values = discover_skills({'user': user, 'project': project})
    assert [item.qualified_name for item in values] == ['project:diagnose', 'user:diagnose']
    assert all(item.trust_state == 'untrusted_guidance' for item in values)
    assert all(not hasattr(item, 'body') for item in values)
    assert all(len(item.content_hash) == 64 for item in values)


@pytest.mark.parametrize('sources', [{}, {'unknown': '.'}, None])
def test_source_registration_is_explicit(sources):
    with pytest.raises(SkillError):
        discover_skills(sources)


def test_outside_hardlinked_and_missing_sources_are_rejected(tmp_path):
    source = tmp_path / 'root'
    path = make_skill(source)
    with pytest.raises(SkillError):
        read_bounded(path, tmp_path / 'other')
    outside = tmp_path / 'hardlink'
    os.link(path, outside)
    with pytest.raises(SkillError):
        read_bounded(path, source)
    with pytest.raises(SkillError):
        discover_skills({'user': tmp_path / 'missing'})


def test_enumeration_has_a_fixed_bound_and_does_not_create_files(tmp_path):
    root = tmp_path / 'sources'
    root.mkdir()
    for index in range(257):
        (root / str(index)).mkdir()
    with pytest.raises(SkillError, match='entry limit'):
        discover_skills({'user': root})
    assert len(list(root.iterdir())) == 257


def test_descriptor_swap_is_rejected_before_returning_foreign_content(tmp_path, monkeypatch):
    root = tmp_path / 'sources'
    path = make_skill(root)
    outside = tmp_path / 'outside'
    outside.write_bytes(b'FAKE_PRIVATE_DO_NOT_EXPOSE')
    original = Path.open

    def swapped(self, *args, **kwargs):
        return original(outside if self == path else self, *args, **kwargs)

    monkeypatch.setattr(Path, 'open', swapped)
    with pytest.raises(SkillError) as error:
        read_bounded(path, root)
    assert 'FAKE_PRIVATE' not in str(error.value)


def test_linked_source_root_cannot_redirect_discovery(tmp_path):
    import subprocess

    outside = tmp_path / 'outside'
    make_skill(outside)
    alias = tmp_path / 'alias'
    if os.name == 'nt':
        result = subprocess.run(['cmd', '/c', 'mklink', '/J', str(alias), str(outside)],
                                capture_output=True, timeout=10, check=False)
        assert result.returncode == 0
    else:
        alias.symlink_to(outside, target_is_directory=True)
    try:
        with pytest.raises(SkillError):
            discover_skills({'user': alias})
        with pytest.raises(SkillError):
            read_bounded(alias / 'diagnose/SKILL.md', alias)
        assert (outside / 'diagnose/SKILL.md').is_file()
    finally:
        if os.name == 'nt':
            alias.rmdir()  # only this test-created junction, never its target
        else:
            alias.unlink()
