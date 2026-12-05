"""A bounded numeric CSV projection; nulls stay missing and can be recomputed."""
import csv
import hashlib
import io
import json
import math
import re
from pathlib import Path

from ..evidence.artifacts import checked_path
from ..repository.workspace import write_json
from ..tasks.spec import _unique_object, canonical_json, digest, relative_path
from .dataset import _integer
from .metrics import STATES

DOCUMENT_LIMIT = 4 * 1024 * 1024


def write_document(path, payload):
    """Only caller-owned evaluation records; reuse existing fsync/replace writes."""
    if not isinstance(payload, dict):
        raise TypeError('evaluation record must be a JSON object')
    raw = canonical_json(payload).encode()
    if len(raw) > DOCUMENT_LIMIT:
        raise ValueError('evaluation record exceeds size limit')
    path = checked_path(Path(path).absolute())
    write_json(path, {'schema_version': 1, 'payload': payload, 'sha256': digest(raw)})
    return digest(raw)


def read_document(path):
    path = checked_path(Path(path).absolute())
    with path.open('rb') as stream:
        raw = stream.read(DOCUMENT_LIMIT + 1)
    if len(raw) > DOCUMENT_LIMIT:
        raise ValueError('evaluation record exceeds size limit')
    try:
        value = json.loads(raw, object_pairs_hook=_unique_object, parse_int=_integer)
        if (not isinstance(value, dict) or set(value) != {'schema_version', 'payload', 'sha256'}
                or type(value['schema_version']) is not int or value['schema_version'] != 1
                or not isinstance(value['payload'], dict)
                or value['sha256'] != digest(canonical_json(value['payload']).encode())):
            raise ValueError('evaluation record checksum or schema mismatch')
    except (RecursionError, UnicodeError) as error:
        raise ValueError('invalid bounded evaluation record') from error
    return value['payload']


def verify_report_bundle(root, *, result_hash, manifest_hash):
    root = checked_path(Path(root).absolute())
    with checked_path(root / 'manifest.json').open('rb') as stream:
        raw = stream.read(1024 * 1024 + 1)
    if len(raw) > 1024 * 1024 or digest(raw) != manifest_hash:
        raise ValueError('report manifest missing or changed')
    manifest = json.loads(raw, object_pairs_hook=_unique_object)
    if (not isinstance(manifest, dict) or set(manifest) != {'schema_version', 'files'}
            or type(manifest['schema_version']) is not int or manifest['schema_version'] != 1
            or not isinstance(manifest['files'], dict) or not 4 <= len(manifest['files']) <= 2048
            or not {'result.json', 'events.jsonl', 'patch.diff', 'report.md'}.issubset(manifest['files'])):
        raise ValueError('bounded report manifest required')
    total = 0
    result_bytes = None
    for name, expected in manifest['files'].items():
        relative_path(name)
        path = checked_path(root / name)
        if not path.is_relative_to(root) or not isinstance(expected, str) or re.fullmatch('[a-f0-9]{64}', expected) is None:
            raise ValueError('invalid report artifact reference')
        checksum = hashlib.sha256()
        captured = []
        with path.open('rb') as stream:
            for block in iter(lambda: stream.read(65536), b''):
                total += len(block)
                if total > 128 * 1024 * 1024:
                    raise ValueError('report bundle exceeds bounded size')
                checksum.update(block)
                if name == 'result.json':
                    captured.append(block)
                    if sum(map(len, captured)) > DOCUMENT_LIMIT:
                        raise ValueError('report result exceeds bound')
        if checksum.hexdigest() != expected:
            raise ValueError('report artifact missing or changed')
        if name == 'result.json':
            result_bytes = b''.join(captured)
    if result_bytes is None or digest(result_bytes) != result_hash:
        raise ValueError('result and report record disagree')
    return json.loads(result_bytes, object_pairs_hook=_unique_object)

INTEGER_FIELDS = ('requests', 'actions', 'tool_failures', 'prompt_tokens', 'completion_tokens')
FLOAT_FIELDS = ('cost_usd', 'elapsed_seconds')
FIELDS = ('case_id', 'verdict', 'reason', *INTEGER_FIELDS, *FLOAT_FIELDS)


def _record(row):
    case_id, verdict, reason = row.get('case_id'), row.get('verdict'), row.get('reason') or ''
    if (not isinstance(case_id, str) or re.fullmatch(r'SYN-[DH]0[1-4]', case_id) is None
            or verdict not in STATES or not isinstance(reason, str) or re.fullmatch(r'[a-z0-9_]{0,128}', reason) is None):
        raise ValueError('bounded synthetic identity, verdict and machine reason required')
    result = {'case_id': case_id, 'verdict': verdict, 'reason': reason}
    for field in (*INTEGER_FIELDS, *FLOAT_FIELDS):
        value = row.get(field)
        if value is not None and (type(value) not in ((int,) if field in INTEGER_FIELDS else (int, float))
                                  or not math.isfinite(value) or not 0 <= value < 2 ** 63):
            raise ValueError('invalid measured CSV metric')
        result[field] = value
    return result


def encode_csv(results):
    rows = [_record(row) for row in results]
    if len(rows) > 8 or len({row['case_id'] for row in rows}) != len(rows):
        raise ValueError('one projection per frozen case required')
    output = io.StringIO(newline='')
    writer = csv.DictWriter(output, FIELDS, lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


def decode_csv(text):
    if not isinstance(text, str) or len(text.encode()) > 65536 or '\x00' in text:
        raise ValueError('bounded UTF-8 CSV required')
    reader = csv.DictReader(io.StringIO(text, newline=''))
    if tuple(reader.fieldnames or ()) != FIELDS:
        raise ValueError('CSV fields differ from the declared projection')
    rows: list[dict] = []
    for row in reader:
        if set(row) != set(FIELDS) or any(value is None for value in row.values()) or len(rows) >= 8:
            raise ValueError('invalid CSV row shape or count')
        for field in INTEGER_FIELDS:
            if row[field] and re.fullmatch('[0-9]{1,19}', row[field]) is None:
                raise ValueError('invalid nonnegative integer metric')
            row[field] = int(row[field]) if row[field] else None
        for field in FLOAT_FIELDS:
            row[field] = float(row[field]) if row[field] else None
        rows.append(_record(row))
    if len({row['case_id'] for row in rows}) != len(rows):
        raise ValueError('duplicate CSV case')
    return rows
