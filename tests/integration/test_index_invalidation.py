"""Real SQLite derived cache manifests isolate candidate bytes and preserve task facts."""
from dataclasses import replace

import pytest

from mendtrace.indexing import cache as module
from mendtrace.indexing.cache import IndexCache
from mendtrace.storage.database import Database, StorageError
from mendtrace.tasks.lifecycle import StateConflict
from mendtrace.tasks.store import TaskStore


@pytest.fixture
def index_input(owned_workspace, tmp_path):
    _, spec, _ = owned_workspace
    store = TaskStore(Database(tmp_path / 'index.sqlite'))
    store.create(spec)
    return store, spec


def test_actual_sqlite_reopen_reuses_identical_hash_without_reparsing(index_input, monkeypatch):
    store, spec = index_input
    files = {'src/a.py': b'def first(): pass\n'}
    initial = IndexCache(store).refresh(spec, files)
    assert initial.cache_hits == 0 and initial.parsed_files == 1
    before = store.get(spec.task_id)
    monkeypatch.setattr(module, 'parse_python', lambda data: pytest.fail('cache hit must not reparse'))
    reopened = TaskStore(Database(store.database.path))
    cached = IndexCache(reopened).refresh(spec, files)
    assert cached.cache_hits == 1 and cached.parsed_files == 0 and cached.files == initial.files
    assert cached.manifest_hash == initial.manifest_hash and store.get(spec.task_id) == before


def test_add_edit_delete_rename_and_same_base_two_task_versions_do_not_collide(index_input):
    store, spec = index_input
    other = replace(spec, task_id='second-candidate')
    store.create(other)
    cache = IndexCache(store)
    a = cache.refresh(spec, {'src/a.py': b'def old(): pass\n'})
    b = cache.refresh(other, {'src/a.py': b'\n\ndef alternate(): pass\n'})
    assert a.files[0].parsed.symbols[0].name == 'old'
    assert b.files[0].parsed.symbols[0].start_line == 3
    edited = cache.refresh(spec, {'src/a.py': b'\ndef changed(): pass\n', 'src/added.py': b'class Added: pass\n'})
    assert [f.path for f in edited.files] == ['src/a.py','src/added.py']
    assert edited.files[0].parsed.symbols[0].start_line == 2
    renamed = cache.refresh(spec, {'src/renamed.py': b'\ndef changed(): pass\n'})
    assert [f.path for f in renamed.files] == ['src/renamed.py']
    empty = cache.refresh(spec, {})
    assert empty.files == ()
    still_other = cache.refresh(other, {'src/a.py': b'\n\ndef alternate(): pass\n'})
    assert still_other.cache_hits == 1 and still_other.files[0].parsed.symbols[0].name == 'alternate'
    assert len({a.manifest_hash,b.manifest_hash,edited.manifest_hash,renamed.manifest_hash,empty.manifest_hash}) == 5
    with store.database.transaction() as connection:
        rows = connection.execute('SELECT path,content_hash FROM index_files').fetchall()
        assert [tuple(row) for row in rows] == [('src/a.py',b.files[0].parsed.content_hash)]
        assert connection.execute('SELECT COUNT(*) FROM index_members').fetchone()[0] == 1


@pytest.mark.parametrize('damage', ['{}', b'{}'])
def test_parser_version_change_and_corrupt_derived_row_rebuild_cold(index_input, monkeypatch, damage):
    store, spec = index_input
    data = {'src/a.py': b'def intact(): pass\n'}
    first = IndexCache(store).refresh(spec, data)
    monkeypatch.setattr(module, 'PARSER_VERSION', module.PARSER_VERSION + '-next')
    updated = IndexCache(store).refresh(spec, data)
    assert updated.cache_hits == 0 and updated.parsed_files == 1
    assert updated.files[0].parsed.parser_version != first.files[0].parsed.parser_version
    with store.database.transaction() as connection:
        connection.execute('UPDATE index_files SET parsed_json=? WHERE parser_version=?', (damage, updated.files[0].parsed.parser_version))
    repaired = IndexCache(TaskStore(Database(store.database.path))).refresh(spec, data)
    assert repaired.cache_hits == 0 and repaired.files == updated.files


def test_corrupt_symbol_projection_is_rebuilt_from_source(index_input):
    store, spec = index_input
    data = {'src/a.py': b'def actual(): pass\n'}
    before = IndexCache(store).refresh(spec, data)
    with store.database.transaction() as connection:
        connection.execute("DELETE FROM symbols")
    repaired = IndexCache(store).refresh(spec, data)
    assert repaired.cache_hits == 0 and repaired.files == before.files


def test_publication_failure_rolls_back_and_preserves_previous_manifest(index_input):
    store, spec = index_input
    before = IndexCache(store).refresh(spec, {'src/a.py': b'def before(): pass\n'})
    with store.database.transaction() as connection:
        connection.execute("CREATE TRIGGER fail_index_publish BEFORE INSERT ON index_manifests BEGIN SELECT RAISE(FAIL,'fake cache failure'); END")
    with pytest.raises(StorageError):
        IndexCache(store).refresh(spec, {'src/new.py': b'def after(): pass\n'})
    with store.database.transaction() as connection:
        assert connection.execute('SELECT manifest_hash FROM index_manifests').fetchone()[0] == before.manifest_hash
        assert connection.execute("SELECT COUNT(*) FROM index_files WHERE path='src/new.py'").fetchone()[0] == 0
        connection.execute('DROP TRIGGER fail_index_publish')
    assert IndexCache(store).refresh(spec, {'src/a.py': b'def before(): pass\n'}).cache_hits == 1


def test_cancellation_between_parse_and_commit_prevents_new_manifest(index_input, monkeypatch):
    store, spec = index_input
    original = module.parse_python
    def cancel(data):
        value = original(data)
        store.request_cancel(spec.task_id)
        return value
    monkeypatch.setattr(module, 'parse_python', cancel)
    with pytest.raises(StateConflict):
        IndexCache(store).refresh(spec, {'src/a.py': b'def never_publish(): pass\n'})
    with store.database.transaction() as connection:
        assert connection.execute('SELECT COUNT(*) FROM index_manifests').fetchone()[0] == 0


@pytest.mark.parametrize('files', [{'.env/private.py': b''},{'../a.py': b''},{'src/a.txt': b''},{'src/a.py': 'text'},{'src/a.py': b'x' * 1048577},{'Src/a.py':b'', 'src/b.py':b''}])
def test_unsafe_paths_types_and_sizes_never_publish(index_input, files):
    store, spec = index_input
    with pytest.raises(ValueError):
        IndexCache(store).refresh(spec, files)
    with store.database.transaction() as connection:
        assert connection.execute('SELECT COUNT(*) FROM index_manifests').fetchone()[0] == 0


def test_stale_frozen_input_cannot_publish(index_input):
    store, spec = index_input
    changed = replace(spec, issue_snapshot='unaccepted changed input')
    with pytest.raises(StateConflict):
        IndexCache(store).refresh(changed, {'src/a.py': b'x=1\n'})
    with store.database.transaction() as connection:
        assert connection.execute('SELECT COUNT(*) FROM index_manifests').fetchone()[0] == 0


def test_file_count_bound_rejects_without_partial_manifest(index_input):
    store, spec = index_input
    with pytest.raises(ValueError):
        IndexCache(store).refresh(spec, {f'src/file{i}.py': b'' for i in range(513)})
    with store.database.transaction() as connection:
        assert connection.execute('SELECT COUNT(*) FROM index_files').fetchone()[0] == 0


def test_v6_upgrade_preserves_all_old_checksums_and_task_event_rows(owned_workspace, tmp_path, monkeypatch):
    from mendtrace.storage import database as database_module
    from mendtrace.storage.migrations import MIGRATIONS

    _, spec, _ = owned_workspace
    path = tmp_path / 'upgrade-v6.sqlite'
    with monkeypatch.context() as context:
        context.setattr(database_module, 'MIGRATIONS', MIGRATIONS[:6])
        legacy = TaskStore(Database(path))
        legacy.create(spec)
        with legacy.database.transaction() as connection:
            old_ledger = [tuple(row) for row in connection.execute('SELECT * FROM schema_migrations ORDER BY version')]
            old_tasks = [tuple(row) for row in connection.execute('SELECT * FROM tasks')]
            old_events = [tuple(row) for row in connection.execute('SELECT * FROM events')]
            old_versions = [tuple(row) for row in connection.execute('SELECT * FROM task_versions')]
    upgraded = Database(path)
    with upgraded.transaction() as connection:
        assert connection.execute('PRAGMA user_version').fetchone()[0] == 8
        assert [tuple(row) for row in connection.execute('SELECT * FROM schema_migrations WHERE version<=6 ORDER BY version')] == old_ledger
        assert [tuple(row) for row in connection.execute('SELECT * FROM tasks')] == old_tasks
        assert [tuple(row) for row in connection.execute('SELECT * FROM events')] == old_events
        assert [tuple(row) for row in connection.execute('SELECT * FROM task_versions')] == old_versions
        assert connection.execute('SELECT COUNT(*) FROM index_files').fetchone()[0] == 0


def test_explicit_rebuild_matches_cold_results_and_preserves_other_candidate(index_input):
    store, spec = index_input
    other = replace(spec, task_id='other-build')
    store.create(other)
    cache = IndexCache(store)
    files = {'src/a.py': b'def exact(): pass\n'}
    cold = cache.refresh(spec,files)
    cache.refresh(other,{'src/a.py': b'def other(): pass\n'})
    rebuilt = cache.refresh(spec,files,rebuild=True)
    assert rebuilt.files == cold.files and rebuilt.manifest_hash == cold.manifest_hash
    assert rebuilt.cache_hits == 0 and rebuilt.parsed_files == 1
    assert cache.refresh(other,{'src/a.py': b'def other(): pass\n'}).cache_hits == 1


def test_metadata_total_overflow_never_publishes_a_partial_manifest(index_input,monkeypatch):
    from dataclasses import asdict

    from mendtrace.tasks.spec import canonical_json

    store,spec=index_input
    raw=b'def bounded(): pass\n'
    cache=IndexCache(store)
    before=cache.refresh(spec,{'src/a.py':raw})
    size=len(canonical_json(asdict(module.parse_python(raw))).encode())
    monkeypatch.setattr(module,'MAX_TOTAL_RECORD_BYTES',size+1)
    with pytest.raises(ValueError,match='total_metadata_limit'):
        cache.refresh(spec,{'src/a.py':raw,'src/b.py':raw})
    with store.database.transaction() as connection:
        assert connection.execute('SELECT manifest_hash FROM index_manifests').fetchone()[0]==before.manifest_hash
        assert connection.execute("SELECT COUNT(*) FROM index_files WHERE path='src/b.py'").fetchone()[0]==0
