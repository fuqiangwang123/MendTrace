"""Bounded local stability exercises; no model provider, credentials or network client."""
import argparse
import concurrent.futures
import io
import json
import sys
import threading
import time
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mendtrace.evidence.artifacts import ArtifactStore, CaptureLimits
from mendtrace.evidence.events import Event
from mendtrace.evidence.report import ReportBuilder
from mendtrace.indexing.query import IndexService
from mendtrace.indexing.repomap import build_repo_map
from mendtrace.memory.retrieval import search
from mendtrace.memory.store import MemoryStore
from mendtrace.repository.git import git, inspect_repository
from mendtrace.repository.workspace import prepare_workspace
from mendtrace.storage.database import Database
from mendtrace.tasks.lifecycle import StateConflict
from mendtrace.tasks.spec import ProfileCatalog, TaskSpec
from mendtrace.tasks.store import TaskStore


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    results = []
    before_threads = threading.active_count()

    def record(name, facts, begin):
        results.append({'scenario': name, 'seconds': time.monotonic() - begin, **facts})
        (output / 'summary.json').write_text(json.dumps({'results': results, 'seconds': time.monotonic() - started,
            'model_requests': 0, 'raw_evidence_preserved': True, 'peak_memory': 'not measured'}, indent=2), encoding='utf-8')
        if time.monotonic() - started > 900:
            raise TimeoutError('bounded stability wall deadline')

    store = TaskStore(Database(output / 'facts.sqlite'))
    specs = []
    for number in range(12):
        spec = TaskSpec(f'stable-{number}', 'local_issue', 'synthetic stability only', 'stable-repo', 'a' * 40,
                        (), ('src',), ('tests',), 'exec', 'verify')
        store.create(spec)
        specs.append(spec)
    begin = time.monotonic()
    def write_events(number):
        for iteration in range(100):
            store.events.emit(Event(specs[number].task_id, 'task.transitioned', {'synthetic_iteration': iteration}))
        with store.database.transaction() as connection:
            return connection.execute('SELECT COUNT(*) FROM events WHERE task_id=?', (specs[number].task_id,)).fetchone()[0]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        counts = list(pool.map(write_events, range(4)))
    assert counts == [101] * 4, counts
    record('sqlite-four-writers', {'workers': 4, 'writes_per_worker': 100, 'event_counts': counts}, begin)
    begin = time.monotonic()
    barrier = threading.Barrier(8)
    def lease_compete(number):
        barrier.wait(timeout=30)
        try:
            return store.acquire_lease(specs[0].task_id, f'owner-{number}', ttl=300)
        except StateConflict:
            return None
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        leases = list(pool.map(lease_compete, range(8)))
    winners = [lease for lease in leases if lease is not None]
    assert len(winners) == 1
    store.release_lease(winners[0])
    record('same-task-contention', {'competitors': 8, 'owners': 1, 'rejections': 7}, begin)
    begin = time.monotonic()
    with store.database.transaction() as connection:
        for iteration in range(1600):
            store.events.emit(Event(specs[0].task_id, 'task.transitioned', {'synthetic_iteration': iteration}), connection=connection)
    artifacts = ArtifactStore(store.database, output / 'artifacts')
    captured = artifacts.capture_output(io.BytesIO(b'x' * 1024 * 1024),
        CaptureLimits(action_bytes=65536, preview_bytes=1024, task_bytes=1048576), task_id=specs[0].task_id)
    assert captured.ref is not None and not captured.ref.complete
    bundle = ReportBuilder(store, artifacts).build(specs[0].task_id, output / 'report')
    assert json.loads(bundle.result.read_text(encoding='utf-8'))['verdict'] != 'verified'
    record('bounded-output-events-export', {'input_bytes': 1048576, 'action_limit': 65536,
        'extra_events': 1600, 'truncated_evidence_cannot_verify': True}, begin)
    begin = time.monotonic()
    clock = [1000.0]
    memory = MemoryStore(store.database, clock=lambda: clock[0])
    for number in range(500):
        entry = memory.propose('stable-repo', 'a' * 40, f'synthetic arithmetic entry {number}', expires_at=1100.0)
        if number % 2 == 0:
            memory.confirm(entry['id'], entry['current_revision'], entry['content_hash'], human_confirmed=True)
    assert len(search(memory, 'stable-repo', 'a' * 40, 'arithmetic', limit=50)) == 50
    assert search(memory, 'other-repo', 'a' * 40, 'arithmetic') == []
    assert search(memory, 'stable-repo', 'b' * 40, 'arithmetic') == []
    clock[0] = 1200.0
    assert search(memory, 'stable-repo', 'a' * 40, 'arithmetic') == []
    assert memory.cleanup_expired()['expired_entries'] == 500
    record('memory-scale-filter-ttl', {'entries': 500, 'confirmed': 250, 'expired': 500}, begin)
    begin = time.monotonic()
    source = output / 'source'
    git(None, 'init', str(source))
    (source / 'src').mkdir()
    for number in range(200):
        (source / f'src/mod{number}.py').write_text('\n'.join(f'def fn{i}():\n    return {number + i}\n' for i in range(10)), encoding='utf-8')
    git(source, 'add', '.')
    git(source, '-c', 'user.name=Stability fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-m', 'synthetic index baseline')
    sha = git(source, 'rev-parse', 'HEAD').decode().strip()
    snapshot = inspect_repository(source, sha)
    def workspace(number):
        spec = TaskSpec(f'index-{number}', 'local_issue', 'find fn0', snapshot.repository_id, sha,
                        (), ('src',), (), 'exec', 'verify')
        handle = prepare_workspace(snapshot, spec, output / 'tasks', profiles=ProfileCatalog(frozenset({'exec'}), frozenset({'verify'})))
        store.create(spec)
        return handle
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        handles = list(pool.map(workspace, range(4)))
    assert len({handle.checkout for handle in handles}) == 4
    service = IndexService(store, handles[0])
    service.build()
    assert service.find('fn0')['hits']
    (handles[0].checkout / 'src/mod0.py').unlink()
    (handles[0].checkout / 'src/mod1.py').write_text('def replacement_symbol():\n    return 1\n', encoding='utf-8')
    (handles[0].checkout / 'src/added.py').write_text('def added_symbol():\n    return 2\n', encoding='utf-8')
    assert service.find('replacement_symbol')['hits']
    assert service.find('added_symbol')['hits']
    assert all(hit['path'] != 'src/mod0.py' for hit in service.find('fn0')['hits'])
    assert (handles[1].checkout / 'src/mod0.py').is_file()
    for _ in range(3):
        mapping = build_repo_map(service, 'fn0', 256)
        assert mapping.estimated_tokens <= 256
    record('workspace-isolation-index-invalidation', {'workers': 4, 'files': 200, 'functions_per_file': 10,
        'map_repeats': 3, 'map_budget': 256, 'other_workspace_unchanged': True}, begin)
    assert threading.active_count() <= before_threads
    record('thread-release', {'before': before_threads, 'after': threading.active_count(),
        'persistent_reports_databases_are_intentional': True}, time.monotonic())
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True, help='New private output directory; preserve old evidence')
    args = parser.parse_args()
    run(args.output.resolve())


if __name__ == '__main__':
    main()
