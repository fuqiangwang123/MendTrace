"""Bounded Python syntax parsing, without importing or executing target code."""
import ast
import hashlib
import io
import sys
import tokenize
from dataclasses import dataclass

PARSER_VERSION = f'python-ast-v1-py{sys.version_info.major}.{sys.version_info.minor}'
MAX_SOURCE_BYTES = 1024 * 1024


@dataclass(frozen=True)
class PythonSyntax:
    content_hash: str
    tree: ast.Module | None
    parse_error: str | None
    parser_version: str = PARSER_VERSION


def parse_syntax(data: bytes, *, max_bytes: int = MAX_SOURCE_BYTES) -> PythonSyntax:
    if (type(max_bytes) is not int or not 0 < max_bytes <= MAX_SOURCE_BYTES
            or not isinstance(data, bytes) or len(data) > max_bytes):
        raise ValueError('bounded Python bytes required')
    content_hash = hashlib.sha256(data).hexdigest()
    try:
        encoding, _ = tokenize.detect_encoding(io.BytesIO(data).readline)
        tree = ast.parse(data.decode(encoding), filename='<untrusted-source>')
    except (SyntaxError, UnicodeError, ValueError, LookupError, RecursionError, MemoryError) as error:
        return PythonSyntax(content_hash, None, type(error).__name__)
    return PythonSyntax(content_hash, tree, None)
