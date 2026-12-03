"""Parse local source bytes; never import a target or turn diagnostics into authority."""
import ast
import hashlib
import sys
from pathlib import Path

import pytest

from mendtrace.indexing.python_ast import PARSER_VERSION, parse_syntax


def test_mixed_fixture_is_parsed_statically_without_imports_or_execution():
    raw = (Path(__file__).parents[1] / 'fixtures/indexing/mixed_python.txt').read_bytes()
    result = parse_syntax(raw)
    assert result.parse_error is None and isinstance(result.tree, ast.Module)
    assert result.content_hash == hashlib.sha256(raw).hexdigest()
    assert f'py{sys.version_info.major}.{sys.version_info.minor}' in PARSER_VERSION
    assert [node.lineno for node in ast.walk(result.tree) if isinstance(node, ast.AsyncFunctionDef)] == [7]
    assert result.parser_version == PARSER_VERSION


@pytest.mark.parametrize('raw', [b'def broken(', b'\xff\xfe', b'# coding: unknown-codec\n', b'x=\x00'])
def test_bad_syntax_encoding_or_nul_returns_safe_typed_failure_with_original_hash(raw):
    result = parse_syntax(raw)
    assert result.parse_error and result.tree is None
    assert result.content_hash == hashlib.sha256(raw).hexdigest()
    assert 'broken' not in result.parse_error and 'unknown-codec' not in result.parse_error


def test_pep263_and_bom_preserve_original_bytes_in_hash():
    latin = b'# coding: latin-1\nlabel = "caf\xe9"\n'
    utf8 = 'label = "café"\n'.encode()
    for raw in [latin, utf8, b'\xef\xbb\xbf' + utf8]:
        value = parse_syntax(raw)
        assert value.parse_error is None and value.content_hash == hashlib.sha256(raw).hexdigest()
    assert parse_syntax(latin).content_hash != parse_syntax(utf8).content_hash


def test_source_calls_are_syntax_only_and_never_touch_files(tmp_path):
    marker = tmp_path / 'must-not-exist'
    raw = f'from pathlib import Path\nPath({str(marker)!r}).write_text("do not execute")\n'.encode()
    assert parse_syntax(raw).parse_error is None
    assert not marker.exists()


@pytest.mark.parametrize('raw,limit', [(b'x'*11, 10), ('not bytes', 10), (b'', True), (b'', 0), (b'', 1048577)])
def test_input_and_limit_bounds_are_explicit(raw, limit):
    with pytest.raises(ValueError):
        parse_syntax(raw, max_bytes=limit)
