"""Static definitions/imports use real source lines and never a dynamic call graph."""
from pathlib import Path

import pytest

from mendtrace.indexing.symbols import parse_python


def test_mixed_fixture_definitions_decorators_and_imports_have_real_lines():
    raw = (Path(__file__).parents[1] / 'fixtures/indexing/mixed_python.txt').read_bytes()
    parsed = parse_python(raw)
    assert parsed.parse_error is None
    assert [(row.kind, row.qualified_name, row.start_line, row.end_line, row.decorated_start_line) for row in parsed.symbols] == [
        ('class', 'Outer', 5, 10, 4), ('async_method', 'Outer.work', 7, 10, 6), ('function', 'Outer.work.nested', 8, 9, 8)]
    assert [(row.module, row.name, row.alias, row.level, row.start_line) for row in parsed.imports] == [
        ('os.path', None, 'p', 0, 1), ('local', 'name', 'alias', 1, 2)]
    assert 'alias' in parsed.references and 'nested' in parsed.references
    assert parsed.references == tuple(sorted(set(parsed.references)))


def test_lexical_scopes_async_unicode_duplicate_names_and_static_hints():
    parsed = parse_python('class A:\n def same(self): pass\nclass B:\n def same(self): pass\nasync def 工作():\n class Inner:\n  def method(self): return self.value\n return Inner()\n'.encode())
    assert [(row.kind, row.qualified_name) for row in parsed.symbols] == [
        ('class','A'),('method','A.same'),('class','B'),('method','B.same'),
        ('async_function','工作'),('class','工作.Inner'),('method','工作.Inner.method')]
    assert 'self' in parsed.references and 'value' not in parsed.references  # Attribute resolution is not claimed.


def test_relative_star_and_multi_import_metadata_are_explicit():
    result = parse_python(b'import a, b.c as d\nfrom .. import x\nfrom .module import *\n')
    assert [(row.kind,row.module,row.name,row.alias,row.level,row.start_line,row.end_line) for row in result.imports] == [
        ('import','a',None,None,0,1,1),('import','b.c',None,'d',0,1,1),
        ('from',None,'x',None,2,2,2),('from','module','*',None,1,3,3)]


def test_parse_failure_and_record_limit_never_return_partial_symbols():
    broken = parse_python(b'def private_name(')
    assert broken.parse_error == 'SyntaxError' and broken.symbols == broken.imports == broken.references == ()
    bounded = parse_python(b'def a(): pass\ndef b(): pass\n', max_entries=1)
    assert bounded.parse_error == 'symbol_limit_exceeded' and bounded.symbols == bounded.imports == bounded.references == ()


@pytest.mark.parametrize('limit', [True,0,10001])
def test_record_limits_are_validated_before_parsing(limit):
    with pytest.raises(ValueError):
        parse_python(b'', max_entries=limit)
