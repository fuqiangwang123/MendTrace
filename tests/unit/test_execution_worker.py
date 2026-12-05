"""Strict Worker protocol, shared text semantics and path denial with no target imports."""
import json

import pytest

from mendtrace.execution.protocol import parse_request
from mendtrace.execution.worker import execute_operation
from mendtrace.tasks.spec import digest


def payload(name='read_file', arguments=None, **changes):
    result = {'schema_version': 1, 'task_id': 'task', 'input_hash': 'a' * 64, 'action_id': 'action', 'tool_call_id': 'call',
              'tool_name': name, 'arguments': arguments or {'file_path': 'src/app.py'},
              'scope': {'allowed_write_files': ['src/app.py', 'src/new.py'], 'allowed_write_dirs': [], 'protected_paths': ['tests']},
              'expected_sha256': None, 'created_placeholder': False, **changes}
    return json.dumps(result).encode()


@pytest.fixture
def root(tmp_path):
    (tmp_path / 'src').mkdir()
    (tmp_path / 'src/app.py').write_bytes(b'value = 1\nsecond = 2\n')
    return tmp_path


def test_read_slicing_identity_and_search_paths_remain_virtual(root):
    result = execute_operation(payload(arguments={'file_path': 'src/app.py', 'offset': 2, 'limit': 1}), root=root)
    assert result['result']['status'] == 'ok' and result['result']['summary'] == '2\tsecond = 2'
    assert result['result']['task_id'] == 'task' and result['result']['action_id'] == 'action'
    glob = execute_operation(payload('glob', {'path': '.', 'pattern': '**/*.py'}), root=root)
    grep = execute_operation(payload('grep', {'path': 'src', 'pattern': 'second'}), root=root)
    assert glob['result']['summary'] == 'src/app.py'
    assert grep['result']['summary'] == 'src/app.py:2: second = 2'
    assert str(root) not in glob['result']['summary'] and str(root) not in grep['result']['summary']


@pytest.mark.parametrize('eol', [b'\n', b'\r\n'])
def test_edit_reuses_hash_unique_match_and_original_eol(root, eol):
    data = b'value = 1' + eol + b'second = 2' + eol
    (root / 'src/app.py').write_bytes(data)
    frame = execute_operation(payload('edit_file', {'file_path': 'src/app.py', 'old_string': 'value = 1', 'new_string': 'value = 3'},
                                      expected_sha256=digest(data)), root=root)
    after = b'value = 3' + eol + b'second = 2' + eol
    assert frame['result']['status'] == 'ok' and (root / 'src/app.py').read_bytes() == after
    assert frame['before_sha256'] == digest(data) and frame['after_sha256'] == digest(after)


def test_new_owned_file_placeholder_and_empty_write(root):
    (root / 'src/new.py').write_bytes(b'')
    frame = execute_operation(payload('write_file', {'file_path': 'src/new.py', 'content': ''}, created_placeholder=True), root=root)
    assert frame['result']['status'] == 'ok' and frame['before_sha256'] is None and frame['after_sha256'] == digest(b'')


@pytest.mark.parametrize('path', ['../outside', '/etc/passwd', '.git/config', 'tests/test_app.py', 'C:/outside'])
def test_worker_write_denies_escape_and_protected_paths(root, path):
    original = (root / 'src/app.py').read_bytes()
    frame = execute_operation(payload('write_file', {'file_path': path, 'content': 'bad'}), root=root)
    assert frame['result']['status'] == 'denied'
    assert (root / 'src/app.py').read_bytes() == original


def test_changed_precondition_or_invalid_schema_cannot_write(root):
    before = (root / 'src/app.py').read_bytes()
    denied = execute_operation(payload('write_file', {'file_path': 'src/app.py', 'content': 'bad'}, expected_sha256='b' * 64), root=root)
    invalid = execute_operation(payload(arguments={'file_path': 'src/app.py', 'offset': False}), root=root)
    assert denied['result']['status'] == 'denied' and invalid['result']['error_code'] == 'invalid_arguments'
    assert (root / 'src/app.py').read_bytes() == before


def test_unknown_protocol_fields_versions_and_commands_never_evaluate(root):
    for raw in [payload(schema_version=2), payload(extra='untrusted'), payload('bash', {'command': 'anything'}), b'{}', b'x' * (1024 * 1024 + 1)]:
        with pytest.raises(ValueError):
            parse_request(raw)
    assert (root / 'src/app.py').read_bytes() == b'value = 1\nsecond = 2\n'


def test_repository_module_shadowing_is_not_imported_and_unexpected_secrets_block_search(root):
    (root / 'mendtrace.py').write_text("raise RuntimeError('must never import target module')\n")
    assert execute_operation(payload(), root=root)['result']['status'] == 'ok'
    (root / '.env').write_text('fixture-private-value')
    frame = execute_operation(payload('grep', {'path': '.', 'pattern': '.'}), root=root)
    assert frame['result']['status'] == 'denied' and 'fixture-private-value' not in json.dumps(frame)
