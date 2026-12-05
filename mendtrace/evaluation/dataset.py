"""Bounded, content-addressed synthetic task input; no target Python import."""
import json
import re
from dataclasses import dataclass
from pathlib import Path

from ..evidence.artifacts import checked_path
from ..tasks.spec import canonical_json, digest

VERSION_ONE_SHA256 = 'ba9c4d54c3c806aa072a81a031df5fcf41d5cfc6ea6c7054da2e480a71dbbfc1'


def checksum(value):
    return digest(canonical_json(value).encode())

def _unique(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError('duplicate dataset field')
        result[key] = value
    return result


def _integer(text):
    if len(text) > 19:
        raise ValueError('manifest integer exceeds limit')
    return int(text)


@dataclass(frozen=True)
class SyntheticCase:
    id: str
    split: str
    issue: str
    source: str
    fixed_source: str
    tests: str
    case_ids: tuple[str, ...]
    baseline_failed: tuple[str, ...]
    license: str
    source_kind: str
    source_attribution: str
    content_sha256: str


@dataclass(frozen=True)
class Dataset:
    id: str
    version: str
    sha256: str
    cases: tuple[SyntheticCase, ...]
    fault_scenarios: tuple[str, ...]
    public_evaluation_not_blind: bool


def load_frozen_dataset(path=None):
    path = checked_path(Path(path).absolute()) if path is not None else Path(__file__).resolve().parent / 'data/synthetic-v1.json'
    if path.is_symlink() or path.stat().st_size > 1024 * 1024:
        raise ValueError('dataset must be a bounded regular file')
    raw = path.read_bytes()
    if len(raw) > 1024 * 1024:
        raise ValueError('dataset exceeds byte limit')
    try:
        data = json.loads(raw.decode('utf-8'), object_pairs_hook=_unique, parse_int=_integer,
                          parse_constant=lambda _: (_ for _ in ()).throw(ValueError('non-finite JSON')))
    except (UnicodeError, RecursionError) as error:
        raise ValueError('invalid dataset encoding or depth') from error
    if (not isinstance(data, dict)
            or set(data) != {'schema_version', 'id', 'version', 'license', 'public_evaluation_not_blind', 'cases', 'fault_scenarios', 'dataset_sha256'}
            or type(data['schema_version']) is not int or data['schema_version'] != 1
            or data['id'] != 'mendtrace-synthetic' or data['version'] != '1' or data['license'] != 'MIT'
            or data['public_evaluation_not_blind'] is not True
            or data['dataset_sha256'] != VERSION_ONE_SHA256
            or data['dataset_sha256'] != checksum({key: value for key, value in data.items() if key != 'dataset_sha256'})):
        raise ValueError('unsupported or changed frozen dataset')
    expected = {f'SYN-{split}{index:02}' for split in ('D', 'H') for index in range(1, 5)}
    if not isinstance(data['cases'], list) or len(data['cases']) != 8:
        raise ValueError('the version-one dataset requires four development and four public evaluation cases')
    fields = set(SyntheticCase.__dataclass_fields__)
    cases = []
    for row in data['cases']:
        if not isinstance(row, dict) or set(row) != fields:
            raise ValueError('invalid case fields')
        if (row['content_sha256'] != checksum({key: value for key, value in row.items() if key != 'content_sha256'})
                or row['id'] not in expected or row['license'] != 'MIT' or row['source_kind'] != 'synthetic_original'
                or row['split'] != ('development' if row['id'].startswith('SYN-D') else 'evaluation_public')
                or row['case_ids'] != ['tests/test_app.py::test_bug', 'tests/test_app.py::test_regression']
                or row['baseline_failed'] != ['tests/test_app.py::test_bug']):
            raise ValueError('case identity, split, tests or content changed')
        for field in ('issue', 'source', 'fixed_source', 'tests', 'source_attribution'):
            if not isinstance(row[field], str) or not row[field].strip() or len(row[field].encode()) > 65536 or '\x00' in row[field]:
                raise ValueError('case text empty, invalid or too large')
        if row['source'] == row['fixed_source']:
            raise ValueError('standard patch must change source')
        cases.append(SyntheticCase(**{**row, 'case_ids': tuple(row['case_ids']), 'baseline_failed': tuple(row['baseline_failed'])}))
    if {case.id for case in cases} != expected:
        raise ValueError('duplicate or missing frozen case')
    faults = data['fault_scenarios']
    if (not isinstance(faults, list) or len(faults) != 6 or len(set(faults)) != 6
            or any(not isinstance(item, str) or re.fullmatch('[a-z_]{1,64}', item) is None for item in faults)):
        raise ValueError('invalid independent fault scenario set')
    return Dataset(data['id'], data['version'], data['dataset_sha256'], tuple(cases), tuple(faults), True)
