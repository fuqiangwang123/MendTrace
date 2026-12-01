"""F004.1 operation identity; no tool or model execution."""
from dataclasses import FrozenInstanceError, replace
from types import SimpleNamespace

import pytest

from mendtrace.policy.operations import normalize_operation
from tests.unit import test_policy_paths

# Reuse the real-filesystem fixture without importing its name into function scopes.
mapper = test_policy_paths.mapper


def binding(**changes):
    return SimpleNamespace(tool=SimpleNamespace(name='read_file'), write=False, external=False,
                           path_parameter='file_path', directory=False, allow_file=False, **changes)


def snapshot(mapper, arguments=None, **changes):
    options = {'spec': mapper.spec, 'input_version': 1, 'binding': binding(),
               'arguments': {'file_path': 'src/app.py'}, 'mapper': mapper, 'policy_version': '1'}
    options.update(changes)
    if arguments is not None:
        options['arguments'] = arguments
    return normalize_operation(**options)


def test_snapshot_is_detached_frozen_and_deterministic(mapper):
    args = {'file_path': 'src/app.py', 'options': {'limit': 1}}
    first = snapshot(mapper, args)
    second = snapshot(mapper, {'options': {'limit': 1}, 'file_path': 'src/app.py'})
    assert first == second and first.operation_hash == second.operation_hash
    args['options']['limit'] = 2
    assert snapshot(mapper, args).operation_hash != first.operation_hash
    exported = first.to_dict()
    exported['paths']['file_path'] = 'changed'
    assert first.to_dict()['paths']['file_path'] == 'src/app.py'
    with pytest.raises(FrozenInstanceError):
        first.scope = '{}'


@pytest.mark.parametrize('change', ['task', 'input', 'version', 'policy', 'write', 'external', 'command'])
def test_authorization_identity_binds_all_operation_facts(mapper, change):
    first = snapshot(mapper)
    spec = mapper.spec
    tool = binding()
    options = {}
    if change == 'task':
        options['spec'] = replace(spec, task_id='other')
    elif change == 'input':
        options['spec'] = replace(spec, issue_snapshot='changed input')
    elif change == 'version':
        options['input_version'] = 2
    elif change == 'policy':
        options['policy_version'] = '2'
    elif change == 'command':
        options['command_id'] = 'registered-command'
    else:
        setattr(tool, change, True)
        options['binding'] = tool
    assert snapshot(mapper, **options).operation_hash != first.operation_hash


def test_writes_bind_real_preconditions_and_hide_argument_contents(mapper):
    tool = binding()
    tool.write = True
    first = snapshot(mapper, {'file_path': 'src/app.py', 'content': 'private payload'}, binding=tool)
    assert 'private payload' not in first.scope
    assert first.to_dict()['preconditions']['src/app.py'] == mapper.precondition('src/app.py')
    (mapper.handle.checkout / 'src/app.py').write_bytes(b'changed')
    assert snapshot(mapper, {'file_path': 'src/app.py', 'content': 'private payload'}, binding=tool).operation_hash != first.operation_hash


@pytest.mark.parametrize('version', [True, 0, -1, '1'])
def test_invalid_input_versions_are_rejected(mapper, version):
    with pytest.raises(ValueError):
        snapshot(mapper, input_version=version)


@pytest.mark.parametrize('args', [[], {'file_path': '../outside'}, {'file_path': 'src/app.py', 'bad': float('nan')}])
def test_invalid_arguments_fail_before_operation_publication(mapper, args):
    with pytest.raises(ValueError):
        snapshot(mapper, args)


@pytest.mark.parametrize('policy', ['', ' ', None, True])
def test_policy_version_must_be_explicit(mapper, policy):
    with pytest.raises(ValueError):
        snapshot(mapper, policy_version=policy)


def test_capability_metadata_cannot_use_truthy_values(mapper):
    tool = binding()
    tool.write = 1
    with pytest.raises(ValueError, match='capabilities'):
        snapshot(mapper, binding=tool)


def test_serialization_rejects_python_objects_without_echoing_payload(mapper):
    with pytest.raises(ValueError, match='finite JSON') as error:
        snapshot(mapper, {'file_path': 'src/app.py', 'payload': object()})
    assert 'file_path' not in str(error.value)


def test_glob_normalization_checks_resource_pattern(mapper):
    tool = binding()
    tool.tool = SimpleNamespace(name='glob')
    tool.path_parameter = 'path'
    tool.directory = True
    operation = snapshot(mapper, {'pattern': '**/*.py'}, binding=tool)
    assert operation.to_dict()['paths'] == {'path': '.'}
    with pytest.raises(ValueError):
        snapshot(mapper, {'pattern': '../*'}, binding=tool)
