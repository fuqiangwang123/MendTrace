"""Deterministic name resolution and suggestions never silently select guidance."""
import pytest

from mendtrace.skills.models import SkillError
from mendtrace.skills.registry import SkillRegistry
from tests.unit import test_skill_discovery

make_skill = test_skill_discovery.make_skill


def test_duplicate_sources_require_qualified_selection(tmp_path):
    user, project = tmp_path / 'user', tmp_path / 'project'
    make_skill(user)
    make_skill(project)
    registry = SkillRegistry({'user': user, 'project': project})
    with pytest.raises(SkillError, match='ambiguous'):
        registry.resolve('diagnose')
    assert registry.resolve('user:diagnose').source == 'user'
    assert registry.resolve('project:diagnose').source == 'project'
    assert all(not hasattr(item, 'body') for item in registry.metadata)


def test_qualified_duplicate_is_not_silently_overridden(tmp_path):
    make_skill(tmp_path)
    other = tmp_path / 'other/SKILL.md'
    other.parent.mkdir()
    other.write_text('---\nname: diagnose\ndescription: second\n---\nbody', encoding='utf-8')
    with pytest.raises(SkillError, match='duplicate'):
        SkillRegistry({'user': tmp_path})


def test_keyword_candidates_are_stable_and_explicit(tmp_path):
    make_skill(tmp_path, 'alpha')
    make_skill(tmp_path, 'beta')
    registry = SkillRegistry({'user': tmp_path})
    assert [item.name for item in registry.keyword_candidates('inspect errors')] == ['alpha', 'beta']
    assert [item.name for item in registry.keyword_candidates('inspect errors', limit=1)] == ['alpha']
    assert registry.keyword_candidates('unmatched') == ()
    assert registry.resolve('alpha').qualified_name == 'user:alpha'


@pytest.mark.parametrize('name', ['', None, {}, 'x' * 129])
def test_invalid_or_unbounded_lookup_is_explicit_error(tmp_path, name):
    make_skill(tmp_path)
    with pytest.raises(SkillError):
        SkillRegistry({'user': tmp_path}).resolve(name)


@pytest.mark.parametrize('query,limit', [('x' * 8193, 5), (None, 5), ('x', True), ('x', 0), ('x', 21)])
def test_query_and_candidate_limit_are_bounded(tmp_path, query, limit):
    make_skill(tmp_path)
    with pytest.raises(SkillError):
        SkillRegistry({'user': tmp_path}).keyword_candidates(query, limit=limit)
