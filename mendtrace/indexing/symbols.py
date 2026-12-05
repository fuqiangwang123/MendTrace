"""Derive lexical definitions/imports, never dynamic bindings or executable guidance."""
import ast
from dataclasses import dataclass

from .python_ast import MAX_SOURCE_BYTES, parse_syntax


@dataclass(frozen=True)
class Symbol:
    kind: str
    name: str
    qualified_name: str
    start_line: int
    end_line: int
    decorated_start_line: int


@dataclass(frozen=True)
class Import:
    kind: str
    module: str | None
    name: str | None
    alias: str | None
    level: int
    start_line: int
    end_line: int


@dataclass(frozen=True)
class ParsedPython:
    content_hash: str
    parser_version: str
    symbols: tuple[Symbol, ...]
    imports: tuple[Import, ...]
    references: tuple[str, ...]
    parse_error: str | None


class _RecordLimit(Exception):
    pass


def parse_python(data: bytes, *, max_bytes: int = MAX_SOURCE_BYTES, max_entries: int = 10000) -> ParsedPython:
    if type(max_entries) is not int or not 0 < max_entries <= 10000:
        raise ValueError('bounded symbol record count required')
    syntax = parse_syntax(data, max_bytes=max_bytes)
    def failed(reason):
        return ParsedPython(syntax.content_hash, syntax.parser_version, (), (), (), reason)
    if syntax.parse_error:
        return failed(syntax.parse_error)
    symbols: list[Symbol] = []
    imports: list[Import] = []
    references: set[str] = set()

    class Definitions(ast.NodeVisitor):
        def __init__(self):
            self.scope = []
            self.kinds = []

        def bound(self):
            if len(symbols) + len(imports) + len(references) > max_entries:
                raise _RecordLimit

        def definition(self, node, kind):
            decorated = min([node.lineno, *[value.lineno for value in node.decorator_list]])
            symbols.append(Symbol(kind, node.name, '.'.join([*self.scope, node.name]), node.lineno,
                                  node.end_lineno or node.lineno, decorated))
            self.bound()
            self.scope.append(node.name)
            self.kinds.append('class' if isinstance(node, ast.ClassDef) else 'function')
            self.generic_visit(node)
            self.kinds.pop()
            self.scope.pop()

        def visit_ClassDef(self, node):
            self.definition(node, 'class')

        def visit_FunctionDef(self, node):
            self.definition(node, 'method' if self.kinds and self.kinds[-1] == 'class' else 'function')

        def visit_AsyncFunctionDef(self, node):
            self.definition(node, 'async_method' if self.kinds and self.kinds[-1] == 'class' else 'async_function')

        def visit_Import(self, node):
            for value in node.names:
                imports.append(Import('import', value.name, None, value.asname, 0, node.lineno, node.end_lineno or node.lineno))
                self.bound()

        def visit_ImportFrom(self, node):
            for value in node.names:
                imports.append(Import('from', node.module, value.name, value.asname, node.level, node.lineno, node.end_lineno or node.lineno))
                self.bound()

        def visit_Name(self, node):
            if isinstance(node.ctx, ast.Load):
                references.add(node.id)
                self.bound()

    try:
        assert syntax.tree is not None
        Definitions().visit(syntax.tree)
    except _RecordLimit:
        return failed('symbol_limit_exceeded')
    except (RecursionError, MemoryError) as error:
        return failed(type(error).__name__)
    return ParsedPython(syntax.content_hash, syntax.parser_version, tuple(symbols), tuple(imports), tuple(sorted(references)), None)
