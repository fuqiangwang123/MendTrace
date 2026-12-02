"""Skill metadata parsing cannot execute YAML constructors or guidance."""
import pytest

from mendtrace.skills.frontmatter import parse_frontmatter
from mendtrace.skills.models import SkillError


def test_valid_unicode_literal_description_and_unselected_body():
    raw = '---\nname: diagnose\ndescription: |\n  定位 pytest failures\n---\nprivate body\n'.encode()
    metadata, body = parse_frontmatter(raw)
    assert metadata == {'name': 'diagnose', 'description': '定位 pytest failures\n'}
    assert body == 'private body\n' and 'body' not in metadata


@pytest.mark.parametrize('header', [
    'name: a\nname: b\ndescription: text',
    'name: a\ndescription: !!python/object:thing {}',
    'name: a\ndescription: &x text\nother: *x',
    'name: a\ndescription: [nested]',
    'name: a\ndescription: false',
    'name: a\ndescription: text\nrun: command',
    'name: a\ndescription: '+('['*300)+'x'+(']'*300),
    'name: Bad-Name\ndescription: text',
    'name: a\ndescription: " "',
])
def test_malformed_unsafe_or_unsupported_metadata_is_rejected(header):
    with pytest.raises(SkillError):
        parse_frontmatter(('---\n'+header+'\n---\nbody').encode())


@pytest.mark.parametrize('raw', [b'no header', b'---\nname: missing-end', b'\xff', b'---\n\0', b'x'*(128*1024+1)])
def test_input_bytes_are_explicitly_bounded(raw):
    with pytest.raises(SkillError):
        parse_frontmatter(raw)


def test_description_and_header_limits_are_not_bypassed_by_scalars():
    for size in [4097, 17000]:
        with pytest.raises(SkillError):
            parse_frontmatter(('---\nname: a\ndescription: '+('x'*size)+'\n---\nbody').encode())
