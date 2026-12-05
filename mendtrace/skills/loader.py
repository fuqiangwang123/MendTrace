"""Load only explicitly selected guidance bytes pinned to discovered hashes."""
from ..tasks.spec import digest, intrinsic_protected, relative_path
from .discovery import read_bounded
from .frontmatter import parse_frontmatter
from .models import SkillContent, SkillError


def load_skill(registry, name, expected_hash):
    metadata = registry.resolve(name)
    raw = read_bounded(metadata.path, metadata.root)
    if expected_hash != metadata.content_hash or digest(raw) != expected_hash:
        raise SkillError('skill content changed; explicit reselection required')
    values, body = parse_frontmatter(raw)
    if (values['name'], values['description']) != (metadata.name, metadata.description):
        raise SkillError('skill metadata changed')
    return SkillContent(metadata, body, digest(body.encode()))


def load_resource(registry, name, expected_hash, resource_path, resource_hash):
    selected = load_skill(registry, name, expected_hash)
    relative_path(resource_path)
    if intrinsic_protected(resource_path):
        raise SkillError('sensitive or control resource rejected')
    root = selected.metadata.path.parent
    raw = read_bounded(root / resource_path, root, limit=64 * 1024)
    if digest(raw) != resource_hash:
        raise SkillError('resource changed; explicit reselection required')
    try:
        return raw.decode('utf-8')
    except UnicodeError:
        raise SkillError('UTF-8 resource required') from None
