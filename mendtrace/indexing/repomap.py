"""Deterministic static location hints, bounded before shared request assembly."""
from dataclasses import asdict, dataclass

from ..context import estimate_tokens
from ..contextual.assembly import ContextAddition
from ..tasks.spec import canonical_json, digest
from ..tools.base import FILE_MUTATION_LOCK


@dataclass(frozen=True)
class RepoMap:
    text: str
    estimated_tokens: int
    included_paths: tuple[str, ...]
    truncated: bool
    input_hash: str
    source_manifest_hash: str
    index_manifest_hash: str
    permission_grant: bool = False
    dynamic_call_graph_claimed: bool = False


def map_tokens(text):
    return estimate_tokens([{'content': text}]) if text else 0


def build_repo_map(service, query, token_budget, *, scope='.'):
    if type(token_budget) is not int or not 0 <= token_budget <= 8192:
        raise ValueError('map token budget must be an integer from zero to 8192')
    # Query performs scope checks, source revalidation, cache repair and redaction.
    # Retain the same lock across query and final publication validation.
    with FILE_MUTATION_LOCK:
        result = service.find(query, scope=scope, top_k=20)
        rows: list[str] = []
        paths: list[str] = []
        truncated = result['truncated']
        for hit in result['hits']:
            row = canonical_json({key: hit[key] for key in (
                'path', 'start_line', 'end_line', 'source_hash', 'kind', 'qualified_name', 'match_basis')})
            candidate = '\n'.join([*rows, row])
            if map_tokens(candidate) > token_budget:
                truncated = True
                continue
            rows.append(row)
            if hit['path'] not in paths:
                paths.append(hit['path'])
        text = '\n'.join(rows)
        return RepoMap(text, map_tokens(text), tuple(paths), truncated, result['input_hash'],
                       result['source_manifest_hash'], result['index_manifest_hash'])


class RepoMapContextProvider:
    """Trusted host opt-in; the optional body itself is never authoritative."""

    def __init__(self, service, token_budget, *, query=None, scope='.'):
        if type(token_budget) is not int or not 0 <= token_budget <= 8192:
            raise ValueError('bounded explicit map allocation required')
        self.service, self.token_budget, self.scope = service, token_budget, scope
        self.query = query

    def __call__(self):
        if self.token_budget == 0:
            return ()  # Disabled map must not trigger any repository scan.
        query = self.query or self.service.store.spec(self.service.handle.task_id).issue_snapshot
        # Use bounded individual words for long problem descriptions.
        if len(query) > 256 or any(ord(char) < 32 for char in query):
            query = ' '.join(query.split())[:256]
        result = build_repo_map(self.service, query, self.token_budget, scope=self.scope)
        if not result.text:
            return ()
        source_id = 'repomap:' + digest(canonical_json(asdict(result)).encode())
        return (ContextAddition(result.text, source_id, priority=-10),)


@dataclass(frozen=True)
class RepoMapEvaluationProvider:
    """Frozen evaluation configuration, using the live controller request path."""

    token_budget: int = 512
    kind = 'repomap'

    def __post_init__(self):
        if type(self.token_budget) is not int or not 1 <= self.token_budget <= 8192:
            raise ValueError('enabled bounded evaluation RepoMap allocation required')

    @property
    def sha256(self):
        return digest(canonical_json({'kind': 'repomap', 'version': 1, 'token_budget': self.token_budget,
                                      'refresh': 'each_request', 'query': 'frozen_issue_snapshot'}).encode())
