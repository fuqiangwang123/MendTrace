"""Content-addressed SQLite derivatives; current source bytes remain the fact source."""
import json
from dataclasses import asdict, dataclass, replace

from ..repository.git import TreeEntry, check_layout
from ..tasks.lifecycle import StateConflict
from ..tasks.spec import _unique_object, canonical_json, digest, intrinsic_protected, relative_path
from .python_ast import MAX_SOURCE_BYTES, PARSER_VERSION
from .symbols import Import, ParsedPython, Symbol, parse_python

KEY = 'repository_id=? AND revision=? AND path=? AND content_hash=? AND parser_version=?'
MAX_RECORD_BYTES = 4 * 1024 * 1024
MAX_TOTAL_RECORD_BYTES = 32 * 1024 * 1024


@dataclass(frozen=True)
class IndexedFile:
    path: str
    parsed: ParsedPython


@dataclass(frozen=True)
class IndexSnapshot:
    manifest_hash: str
    files: tuple[IndexedFile, ...]
    cache_hits: int
    parsed_files: int


def _decode(raw, expected_hash, parser_version):
    if not isinstance(raw, str) or len(raw.encode()) > MAX_RECORD_BYTES:
        raise ValueError('bounded cache record required')
    value = json.loads(raw, object_pairs_hook=_unique_object)
    if (set(value) != {'content_hash','parser_version','symbols','imports','references','parse_error'}
            or value['content_hash'] != expected_hash or value['parser_version'] != parser_version
            or any(not isinstance(value[key], list) for key in ('symbols','imports','references'))
            or sum(len(value[key]) for key in ('symbols','imports','references')) > 10000
            or value['parse_error'] is not None and (not isinstance(value['parse_error'], str) or len(value['parse_error']) > 100)):
        raise ValueError('cache identity or bounded shape mismatch')
    symbols = tuple(Symbol(**item) for item in value['symbols'])
    imports = tuple(Import(**item) for item in value['imports'])
    references = tuple(value['references'])
    for item in symbols:
        if (item.kind not in {'class','method','async_method','function','async_function'}
                or any(not isinstance(text, str) or not text for text in (item.name,item.qualified_name))
                or any(type(number) is not int for number in (item.start_line,item.end_line,item.decorated_start_line))
                or not 1 <= item.decorated_start_line <= item.start_line <= item.end_line):
            raise ValueError('invalid cached definition')
    for import_record in imports:
        if (import_record.kind not in {'import','from'} or type(import_record.level) is not int or import_record.level < 0
                or type(import_record.start_line) is not int or type(import_record.end_line) is not int or not 1 <= import_record.start_line <= import_record.end_line
                or any(text is not None and not isinstance(text, str) for text in (import_record.module,import_record.name,import_record.alias))):
            raise ValueError('invalid cached import')
    if (any(not isinstance(name, str) or not name for name in references)
            or references != tuple(sorted(set(references)))
            or value['parse_error'] and (symbols or imports or references)):
        raise ValueError('invalid cached hints or partial failure')
    return ParsedPython(expected_hash, parser_version, symbols, imports, references, value['parse_error'])


class IndexCache:
    def __init__(self, store):
        self.store = store
        self.parser_version = PARSER_VERSION

    def _current(self, connection, spec):
        task = self.store._get(connection, spec.task_id)
        row = connection.execute('SELECT spec_hash FROM task_versions WHERE task_id=? AND version=?',
                                 (spec.task_id,task['current_version'])).fetchone()
        if row is None or row['spec_hash'] != spec.input_hash or task['cancel_requested'] or task['state'] == 'cancelled':
            raise StateConflict('index inputs changed or cancellation requested')

    def refresh(self, spec, files, *, rebuild=False):
        # This lower-level API accepts already authorized bytes, never arbitrary host paths.
        if type(rebuild) is not bool:
            raise ValueError('explicit boolean cache rebuild flag required')
        if not isinstance(files, dict) or len(files) > 512 or any(not isinstance(path, str) for path in files):
            raise ValueError('bounded explicit source mapping required')
        total, identities = 0, {}
        for path, raw in sorted(files.items()):
            relative_path(path)
            if (len(path) > 1024 or not path.endswith('.py') or intrinsic_protected(path) or any(part.startswith('.') for part in path.split('/'))
                    or not isinstance(raw, bytes) or len(raw) > MAX_SOURCE_BYTES):
                raise ValueError('bounded nonsensitive Python source bytes required')
            total += len(raw)
            if total > 32 * 1024 * 1024:
                raise ValueError('source manifest byte limit exceeded')
            identities[path] = digest(raw)
        check_layout([TreeEntry(path,'100644',value,len(files[path])) for path,value in identities.items()])
        keys = {path:(spec.repository_id,spec.base_commit,path,content_hash,self.parser_version)
                for path,content_hash in identities.items()}
        cached: dict[str, tuple] = {}
        with self.store.database.transaction() as connection:
            self._current(connection,spec)
            for path, key in keys.items():
                if rebuild:
                    cached[path] = (None,[])
                    continue
                row = connection.execute('SELECT parsed_json,parsed_hash FROM index_files WHERE '+KEY,key).fetchone()
                projection = [item[0] for item in connection.execute('SELECT payload_json FROM symbols WHERE '+KEY+' ORDER BY ordinal',key)]
                cached[path] = (row,projection)
        prepared, changed, hits, metadata_bytes = [], {}, 0, 0
        for path, key in keys.items():
            row, projection = cached[path]
            try:
                if row is None or not isinstance(row['parsed_json'], str) or digest(row['parsed_json'].encode()) != row['parsed_hash']:
                    raise ValueError('missing or corrupt derived cache')
                parsed = _decode(row['parsed_json'],identities[path],self.parser_version)
                line_count = len(files[path].splitlines())
                if any(item.end_line > line_count for item in (*parsed.symbols,*parsed.imports)):
                    raise ValueError('cached line outside source')
                if projection != [canonical_json(asdict(item)) for item in parsed.symbols]:
                    raise ValueError('symbol projection differs from cached parse')
                hits += 1
            except (ValueError,TypeError,KeyError,RecursionError):
                parsed = replace(parse_python(files[path]),parser_version=self.parser_version)
                encoded = canonical_json(asdict(parsed))
                if len(encoded.encode()) > MAX_RECORD_BYTES:
                    parsed = ParsedPython(identities[path],self.parser_version,(),(),(),'cache_record_exceeds_limit')
                    encoded = canonical_json(asdict(parsed))
                changed[path] = (encoded,digest(encoded.encode()))
            metadata_bytes += len(canonical_json(asdict(parsed)).encode())
            if metadata_bytes > MAX_TOTAL_RECORD_BYTES:
                raise ValueError('index_total_metadata_limit')
            prepared.append(IndexedFile(path,parsed))
        files_json = canonical_json(identities)
        manifest_hash = digest(canonical_json({'input_hash':spec.input_hash,'repository_id':spec.repository_id,
            'revision':spec.base_commit,'parser_version':self.parser_version,'files':identities}).encode())
        with self.store.database.transaction() as connection:
            self._current(connection,spec)
            for item in prepared:
                key = keys[item.path]
                encoded = canonical_json(asdict(item.parsed))
                connection.execute('INSERT INTO index_files VALUES (?,?,?,?,?,?,?) ON CONFLICT(repository_id,revision,path,content_hash,parser_version) '
                    'DO UPDATE SET parsed_json=excluded.parsed_json,parsed_hash=excluded.parsed_hash',(*key,encoded,digest(encoded.encode())))
                connection.execute('DELETE FROM symbols WHERE '+KEY,key)
                for ordinal, symbol in enumerate(item.parsed.symbols):
                    connection.execute('INSERT INTO symbols VALUES (?,?,?,?,?,?,?)',(*key,ordinal,canonical_json(asdict(symbol))))
            connection.execute('INSERT INTO index_manifests VALUES (?,?,?,?,?,?,?) ON CONFLICT(task_id,input_hash) '
                'DO UPDATE SET repository_id=excluded.repository_id,revision=excluded.revision,parser_version=excluded.parser_version,'
                'files_json=excluded.files_json,manifest_hash=excluded.manifest_hash',
                (spec.task_id,spec.input_hash,spec.repository_id,spec.base_commit,self.parser_version,files_json,manifest_hash))
            connection.execute('DELETE FROM index_members WHERE task_id=? AND input_hash=?',(spec.task_id,spec.input_hash))
            for path,key in keys.items():
                connection.execute('INSERT INTO index_members VALUES (?,?,?,?,?,?,?)',(spec.task_id,spec.input_hash,*key))
            connection.execute('DELETE FROM index_files WHERE NOT EXISTS (SELECT 1 FROM index_members m WHERE '
                'm.repository_id=index_files.repository_id AND m.revision=index_files.revision AND m.path=index_files.path '
                'AND m.content_hash=index_files.content_hash AND m.parser_version=index_files.parser_version)')
        return IndexSnapshot(manifest_hash,tuple(prepared),hits,len(changed))
