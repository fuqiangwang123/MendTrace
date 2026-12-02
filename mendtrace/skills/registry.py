"""Source-qualified metadata resolution and deterministic suggestions; no activation."""
import re

from .discovery import discover_skills
from .models import SkillError


class SkillRegistry:
    def __init__(self, trusted_roots):
        self.metadata = discover_skills(trusted_roots)
        self._entries = {item.qualified_name: item for item in self.metadata}

    def resolve(self, name):
        if not isinstance(name, str) or not name or len(name) > 128:
            raise SkillError('bounded explicit skill name required')
        if name in self._entries:
            return self._entries[name]
        candidates = [item for item in self.metadata if item.name == name]
        if len(candidates) != 1:
            raise SkillError('skill name missing or ambiguous; use source-qualified name')
        return candidates[0]

    def load_skill(self, name, expected_hash):
        from .loader import load_skill
        return load_skill(self, name, expected_hash)

    def load_resource(self, name, expected_hash, resource_path, resource_hash):
        from .loader import load_resource
        return load_resource(self, name, expected_hash, resource_path, resource_hash)

    def keyword_candidates(self, query, *, limit=5):
        if not isinstance(query, str) or len(query) > 8192 or type(limit) is not int or not 1 <= limit <= 20:
            raise SkillError('bounded query and result limit required')
        words = set(re.findall(r'[\w-]+', query.casefold()))
        def score(item):
            return len(words & set(re.findall(r'[\w-]+', (item.name + ' ' + item.description).casefold())))
        return tuple(sorted((item for item in self.metadata if score(item)), key=lambda item: (-score(item), item.qualified_name))[:limit])
