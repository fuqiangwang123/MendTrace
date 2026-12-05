"""Fixed image/resource/command profiles cannot be supplied by untrusted task text."""
import json
from dataclasses import asdict, replace

import pytest

from mendtrace.execution.doctor import ExecutionUnavailable
from mendtrace.execution.profiles import ExecutionProfile, RegisteredCommand, bind_profile, load_execution_profiles
from mendtrace.storage.database import Database
from mendtrace.tasks.spec import TaskSpec, load_profile_catalog
from mendtrace.tasks.store import TaskStore


def profile():
    return ExecutionProfile('exec', 'sha256:' + 'a' * 64, (RegisteredCommand('tests', ['python', '-I', '-m', 'pytest']),))


@pytest.mark.parametrize('field,value', [('image_id', 'python:latest'), ('cpus', float('inf')), ('cpus', True),
                                      ('memory_bytes', 0), ('pids', True), ('tmpfs_bytes', -1), ('command_timeout', 0),
                                      ('worker_protocol', True)])
def test_unbounded_resources_or_mutable_image_are_rejected(field, value):
    with pytest.raises(ValueError):
        replace(profile(), **{field: value})


def test_command_ids_resolve_only_pre_registered_immutable_argv():
    item = profile()
    assert item.resolve('tests') == ('python', '-I', '-m', 'pytest')
    with pytest.raises(ExecutionUnavailable):
        item.resolve('unregistered')
    for argv in [[], ['bash', '-c', 'anything'], ['cmd.exe', '/c', 'anything'], ['python', '\0']]:
        with pytest.raises(ValueError):
            RegisteredCommand('bad', argv)
    with pytest.raises(ValueError):
        replace(item, commands=[item.commands[0], item.commands[0]])
    original = asdict(item)
    original['commands'][0]['argv'] = ['untrusted']
    assert item.resolve('tests')[0] == 'python'
    assert len(item.sha256) == 64


def test_catalog_reuses_existing_admission_ids_and_requires_runtime_definitions(tmp_path):
    path = tmp_path / 'profiles.json'
    item = profile()
    path.write_text(json.dumps({'execution': {'exec': asdict(item)}, 'verification': ['verify']}), encoding='utf-8')
    admission = load_profile_catalog(path)
    assert admission.execution == frozenset({'exec'}) and admission.verification == frozenset({'verify'})
    assert load_execution_profiles(path)['exec'] == item
    path.write_text(json.dumps({'execution': ['exec'], 'verification': ['verify']}), encoding='utf-8')
    assert load_profile_catalog(path).execution == frozenset({'exec'})
    with pytest.raises(ValueError, match='trusted execution profile'):
        load_execution_profiles(path)


def test_bound_profile_hash_cannot_change_across_restart(tmp_path):
    database = Database(tmp_path / 'facts.sqlite')
    store = TaskStore(database)
    spec = TaskSpec('task', 'local_issue', 'fixture', 'repo', 'a' * 40, ('src/a.py',), (), (), 'exec', 'verify')
    store.create(spec)
    item = profile()
    bind_profile(store, 'task', item)
    bind_profile(TaskStore(Database(database.path)), 'task', item)
    with pytest.raises(ExecutionUnavailable, match='content_changed'):
        bind_profile(store, 'task', replace(item, memory_bytes=2 * 1024 ** 3))
    with pytest.raises(ExecutionUnavailable, match='profile_id_mismatch'):
        bind_profile(store, 'task', replace(item, id='other'))
    with database.transaction() as connection:
        row = connection.execute('SELECT * FROM task_profiles').fetchone()
        assert row['sha256'] == item.sha256 and row['profile_json'] == item.json
    assert [event['type'] for event in store.events.query('task')].count('profile.bound') == 1


class ImageCLI:
    context = 'fixture'
    def __init__(self, **changes):
        self.config = {'Labels': {'io.mendtrace.project': 'MendTrace', 'io.mendtrace.worker-protocol': '1'},
                       'User': '1000:1000', 'Entrypoint': ['python', '-I', '-m', 'mendtrace.execution.worker'], **changes}
    def json(self, args):
        if args[0] == 'version':
            return {'Client': {'Version': 'fixture'}, 'Server': {'Version': 'fixture', 'Os': 'linux'}}
        return [{'Id': args[-1], 'Os': 'linux', 'Config': self.config}]


def test_image_must_match_trusted_worker_contract_not_just_python_tag():
    assert profile().inspect_image(ImageCLI())['profile_hash'] == profile().sha256
    for changes in [{'User': 'root'}, {'Entrypoint': ['untrusted']}, {'Labels': {}}]:
        with pytest.raises(ExecutionUnavailable, match='worker_image_contract'):
            profile().inspect_image(ImageCLI(**changes))
