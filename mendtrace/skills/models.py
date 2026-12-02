"""Explicitly selected guidance, never an execution or permission capability."""
import re
from dataclasses import dataclass
from pathlib import Path

from ..tasks.spec import canonical_json, digest


class SkillError(ValueError):
    pass


def skill_reference(qualified_name, content_hash):
    if (not isinstance(qualified_name, str) or re.fullmatch(r'(user|project):[a-z][a-z0-9-]{0,63}', qualified_name) is None
            or not isinstance(content_hash, str) or re.fullmatch(r'[a-f0-9]{64}', content_hash) is None):
        raise SkillError('qualified name and exact skill content hash required')
    return 'skill-' + digest(canonical_json({'name': qualified_name, 'content_hash': content_hash}).encode())


@dataclass(frozen=True)
class SkillMetadata:
    name: str
    description: str
    qualified_name: str
    source: str
    path: Path
    root: Path
    content_hash: str
    trust_state: str = 'untrusted_guidance'

    @property
    def reference_id(self):
        return skill_reference(self.qualified_name, self.content_hash)


@dataclass(frozen=True)
class SkillContent:
    metadata: SkillMetadata
    body: str
    body_hash: str
