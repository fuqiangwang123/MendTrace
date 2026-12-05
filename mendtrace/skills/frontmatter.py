"""Bounded flat YAML, without aliases, object tags, nested structures or duplicates."""
import re

import yaml
from yaml.nodes import MappingNode, ScalarNode
from yaml.tokens import AliasToken, AnchorToken, TagToken

from .models import SkillError

MAX_SKILL_BYTES = 128 * 1024
MAX_HEADER_BYTES = 16 * 1024
NAME = re.compile(r'[a-z][a-z0-9-]{0,63}\Z')


def parse_frontmatter(raw):
    if not isinstance(raw, bytes) or len(raw) > MAX_SKILL_BYTES or b'\0' in raw:
        raise SkillError('skill file exceeds bounds or contains NUL')
    try:
        text = raw.decode('utf-8')
    except UnicodeError:
        raise SkillError('UTF-8 skill file required') from None
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != '---':
        raise SkillError('frontmatter required')
    stop = next((index for index, line in enumerate(lines[1:], 1) if line.strip() == '---'), None)
    if stop is None:
        raise SkillError('frontmatter terminator required')
    header = ''.join(lines[1:stop])
    if len(header.encode()) > MAX_HEADER_BYTES:
        raise SkillError('frontmatter exceeds byte limit')
    try:
        for count, token in enumerate(yaml.scan(header), 1):
            if count > 256 or isinstance(token, (AliasToken, AnchorToken, TagToken)):
                raise SkillError('YAML aliases anchors tags or excessive tokens rejected')
        node = yaml.compose(header, Loader=yaml.SafeLoader)
        if not isinstance(node, MappingNode) or not 2 <= len(node.value) <= 4:
            raise SkillError('bounded flat metadata mapping required')
        values = {}
        for key, value in node.value:
            if (not isinstance(key, ScalarNode) or not isinstance(value, ScalarNode)
                    or key.tag != 'tag:yaml.org,2002:str' or value.tag != 'tag:yaml.org,2002:str'
                    or key.value in values):
                raise SkillError('unique string metadata required')
            values[key.value] = value.value
        if set(values) != {'name', 'description'}:
            raise SkillError('metadata supports only name and description')
        if not NAME.fullmatch(values['name']) or not values['description'].strip() or len(values['description'].encode()) > 4096:
            raise SkillError('bounded skill name and description required')
    except (yaml.YAMLError, RecursionError):
        raise SkillError('invalid or excessively nested YAML') from None
    return values, ''.join(lines[stop + 1:])
