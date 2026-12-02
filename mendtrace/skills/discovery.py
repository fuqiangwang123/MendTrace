"""Bounded metadata views from explicitly registered sources; never execute guidance."""
import os
import stat
from pathlib import Path

from ..repository.git import RepositoryError, linked, unlinked_path
from ..tasks.spec import digest
from .frontmatter import MAX_SKILL_BYTES, parse_frontmatter
from .models import SkillError, SkillMetadata


def read_bounded(path, root, limit=MAX_SKILL_BYTES):
    if type(limit) is not int or not 0 < limit <= MAX_SKILL_BYTES:
        raise SkillError('bounded skill input limit required')
    path, root = Path(path).absolute(), Path(root).absolute()
    try:
        unlinked_path(root)
        unlinked_path(path)
        before = path.stat()
        if (not path.is_relative_to(root) or not stat.S_ISREG(before.st_mode)
                or before.st_nlink != 1 or before.st_size > limit):
            raise SkillError('skill path is nonregular, oversized or outside explicit root')
        with path.open('rb') as stream:
            opened = os.fstat(stream.fileno())
            if ((opened.st_dev, opened.st_ino) != (before.st_dev, before.st_ino)
                    or not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1 or opened.st_size > limit):
                raise SkillError('skill source changed before reading')
            raw = stream.read(limit + 1)
        unlinked_path(root)
        unlinked_path(path)
        after = path.stat()
        if ((after.st_dev, after.st_ino) != (opened.st_dev, opened.st_ino)
                or after.st_nlink != 1 or len(raw) > limit):
            raise SkillError('skill source changed or grew beyond limit')
        return raw
    except (OSError, RepositoryError):
        raise SkillError('skill source cannot be read safely') from None


def discover_skills(trusted_roots):
    if not isinstance(trusted_roots, dict) or not trusted_roots or set(trusted_roots) - {'user', 'project'}:
        raise SkillError('explicit user/project source registration required')
    metadata, seen = [], set()
    for source, value in sorted(trusted_roots.items()):
        root = Path(value).absolute()
        try:
            unlinked_path(root)
        except (OSError, RepositoryError):
            raise SkillError('registered skill root is linked or unavailable') from None
        if not root.is_dir():
            raise SkillError('registered skill source directory missing')
        paths = []
        if (root / 'SKILL.md').exists():
            paths.append(root / 'SKILL.md')
        else:
            for count, child in enumerate(root.iterdir(), 1):
                if count > 256:
                    raise SkillError('skill source entry limit exceeded')
                if linked(child):
                    raise SkillError('linked skill source rejected')
                if child.is_dir() and not child.name.startswith('.') and (child / 'SKILL.md').exists():
                    paths.append(child / 'SKILL.md')
        for path in sorted(paths):
            raw = read_bounded(path, root)
            values, _ = parse_frontmatter(raw)
            name = source + ':' + values['name']
            if name in seen:
                raise SkillError('duplicate qualified skill name')
            seen.add(name)
            metadata.append(SkillMetadata(values['name'], values['description'], name, source, path, root, digest(raw)))
    return tuple(metadata)
