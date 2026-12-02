"""Explicitly selected guidance, never an execution or permission capability."""
from dataclasses import dataclass
from pathlib import Path


class SkillError(ValueError):
    pass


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


@dataclass(frozen=True)
class SkillContent:
    metadata: SkillMetadata
    body: str
    body_hash: str
