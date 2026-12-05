"""Frozen synthetic retrieval comparison through actual native tool policy paths.

This compares location evidence, not model reasoning or autonomous repair quality.
"""
import json
import re

import pytest

from mendtrace.context import estimate_tokens
from mendtrace.indexing.tools import IndexSymbolsTool
from mendtrace.llm import ToolCall
from mendtrace.runtime.contracts import ToolStatus
from mendtrace.runtime.dispatcher import DispatchContext, ToolDispatcher, native_bindings
from mendtrace.tasks.spec import canonical_json, digest
from mendtrace.tools.grep import GrepTool
from tests.integration import test_index_cli_tool, test_index_query

query_input = test_index_query.query_input

SOURCES = {
    'src/app.py': '# target is mentioned in a comment\ndef target(): pass\nclass A:\n def target(self): pass\n\n@staticmethod\ndef decorated(): pass\n',
    'src/other.py': 'def outer():\n value = 1\n def inner(): return value\n\nasync def fetch(): pass\n',
    'src/imports.py': 'import os.path as paths\n',
    'src/broken.py': 'def broken(\n broken_marker\n',
}
CASES = (
    ('top_level', 'target', 'src/app.py', 2),
    ('qualified_method', 'A.target', 'src/app.py', 4),
    ('nested_function', 'outer.inner', 'src/other.py', 3),
    ('async_function', 'fetch', 'src/other.py', 5),
    ('import_alias', 'paths', 'src/imports.py', 1),
    ('syntax_text_fallback', 'broken_marker', 'src/broken.py', 2),
    ('decorated_definition', 'decorated', 'src/app.py', 7),
    ('no_match', 'nonexistent_unique_symbol', None, None),
)


@pytest.mark.parametrize('budget', [True, 0, -1, 8193])
def test_evaluation_provider_rejects_disabled_or_invalid_budget(budget):
    from mendtrace.indexing.repomap import RepoMapEvaluationProvider

    with pytest.raises(ValueError):
        RepoMapEvaluationProvider(budget)


def test_evaluation_provider_hash_freezes_map_allocation():
    from mendtrace.indexing.repomap import RepoMapEvaluationProvider

    assert RepoMapEvaluationProvider(512).sha256 == RepoMapEvaluationProvider(512).sha256
    assert RepoMapEvaluationProvider(256).sha256 != RepoMapEvaluationProvider(512).sha256


def test_fixed_eight_queries_compare_actual_grep_and_index_without_effect_claims(query_input, tmp_path):
    service, handle, store, lease = test_index_cli_tool.running(query_input)
    for name, text in SOURCES.items():
        (handle.checkout / name).write_bytes(text.encode())
    dispatcher = ToolDispatcher(DispatchContext(store, handle, lease), native_bindings([GrepTool(), IndexSymbolsTool(service)]))
    frozen_hash = digest(canonical_json({'sources': SOURCES, 'queries': CASES}).encode())
    rows = []
    for identifier, query, path, line in CASES:
        before = dispatcher.dispatch(ToolCall('grep-' + identifier, 'grep', {'pattern': re.escape(query), 'path': 'src', 'include': '*.py'}))
        after = dispatcher.dispatch(ToolCall('index-' + identifier, 'index_symbols', {'query': query}))
        assert before.status == after.status == ToolStatus.OK
        result = json.loads(after.summary)
        if path is None:
            assert result['hits'] == [] and 'No matches found' in before.summary
            grep_correct = True
        else:
            assert any(hit['path'] == path and hit['start_line'] == line and
                       hit['source_hash'] == digest(SOURCES[path].encode()) for hit in result['hits']), (identifier, result)
            grep_correct = f'{path}:{line}:' in before.summary.replace('\\', '/')
        rows.append({'case_id': identifier, 'grep_expected_location_found': grep_correct,
                     'index_expected_location_found': True, 'grep_estimated_tokens': estimate_tokens([{'content': before.summary}]),
                     'index_estimated_tokens': estimate_tokens([{'content': after.summary}]),
                     'index_result_hash': digest(after.summary.encode()), 'grep_result_hash': digest(before.summary.encode())})
    value = {'kind': 'fixed_synthetic_retrieval_comparison', 'fixture_sha256': frozen_hash,
             'denominator': len(CASES), 'queries': rows, 'real_model_effect_measured': False,
             'cost_usd': None, 'limitations': ['Literal grep and lexical symbol lookup have different semantics.',
                'No claim of general recall, token savings, latency improvement or autonomous repair improvement.']}
    (tmp_path / 'retrieval-comparison.json').write_text(canonical_json(value), encoding='utf-8')
    assert len(rows) == 8 and len(store.actions(handle.task_id)) == 16
    assert all((handle.checkout / path).read_bytes() == text.encode() for path, text in SOURCES.items())
    print(canonical_json(value))
