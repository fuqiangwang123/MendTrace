"""Offline fixture preparation. Never loads model configuration or calls a model.

Recovery creates a NEW directory and preserves the old run. No recursive deletion.
"""
import argparse
import json
import uuid
from dataclasses import asdict
from pathlib import Path

from mendtrace.execution.profiles import ExecutionProfile
from mendtrace.repair_demo import CASE_IDS, PATCHED, SOURCE, TESTS
from mendtrace.repository.git import git, inspect_repository
from mendtrace.repository.workspace import prepare_workspace
from mendtrace.skills.registry import SkillRegistry
from mendtrace.storage.database import Database
from mendtrace.tasks.spec import ProfileCatalog, TaskSpec, digest
from mendtrace.tasks.store import TaskStore
from mendtrace.verification.integrity import freeze_profile


def save(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)


def init(root, image_id, multi=False):
    # No existing directory is ever reused, even if empty. Reject linked parents.
    root = root.absolute()
    if root.resolve() != root or any(parent.is_symlink() for parent in (root, *root.parents)):
        raise ValueError('unlinked absolute output required')
    root.mkdir(parents=True, exist_ok=False)
    source = root / 'source'
    git(None, 'init', str(source))
    (source / 'src').mkdir()
    (source / 'tests').mkdir()
    (source / 'src/app.py').write_bytes(SOURCE)
    tests = TESTS
    if multi:
        (source / 'src/service.py').write_bytes(b'from src.app import add\n\ndef total(a, b):\n    return add(a, b) + 1\n')
        tests += b'\nfrom src.service import total\n\ndef test_total():\n    assert total(2, 3) == 5\n'
    (source / 'tests/test_app.py').write_bytes(tests)
    (source / '.gitignore').write_text('__pycache__/\n.pytest_cache/\n', encoding='utf-8')
    git(source, 'add', '.')
    git(source, '-c', 'user.name=MendTrace fixture', '-c', 'user.email=fixture@example.invalid',
        'commit', '-m', 'hands-on known failing baseline')
    sha = git(source, 'rev-parse', 'HEAD').decode().strip()
    snapshot = inspect_repository(source, sha)
    execution, verification = ExecutionProfile('exec', image_id), ExecutionProfile('verify', image_id)
    save(root / 'profiles.json', {'execution': {'exec': asdict(execution)}, 'verification': {'verify': asdict(verification)}})
    skill = root / 'skills/diagnose/SKILL.md'
    skill.parent.mkdir(parents=True)
    skill.write_text('---\nname: diagnose\ndescription: Diagnose a Python arithmetic bug\n---\n'
                     'Read src/app.py and fixed tests before proposing changes. Never change tests.\n', encoding='utf-8')
    info = {'root': str(root), 'source': str(source), 'repository_id': snapshot.repository_id,
            'base_commit': sha, 'image_id': image_id, 'multi': multi}
    save(root / 'lab.json', info)
    return new_task(root)


def new_task(root, skill=False, memory_ref=None):
    info = json.loads((root / 'lab.json').read_text(encoding='utf-8'))
    source = Path(info['source'])
    snapshot = inspect_repository(source, info['base_commit'])
    task_id = 'LAB-' + uuid.uuid4().hex[:12]
    changes = {'src/app.py': (SOURCE, PATCHED)}
    if info['multi']:
        changes['src/service.py'] = (b'from src.app import add\n\ndef total(a, b):\n    return add(a, b) + 1\n',
                                     b'from src.app import add\n\ndef total(a, b):\n    return add(a, b)\n')
    instructions = ('读取 src/app.py 和 tests/test_app.py，定位并修复 add 的算术缺陷，使 add(a, b) 表示相加。'
                    '只改允许的业务文件，不修改测试。使用 write_file 整体写入业务文件，'
                    '保留原有函数签名、空行风格和文件末尾换行。解释原因，最终以独立 Verifier 为准。')
    if info['multi']:
        instructions += '同时检查 src/service.py，使 total(a, b) 等于 add(a, b)，不要额外偏移。'
    selected = SkillRegistry({'user': root / 'skills'}).resolve('user:diagnose') if skill else None
    spec = TaskSpec(task_id, 'test_failure', instructions, snapshot.repository_id, info['base_commit'],
                    tuple(changes), (), ('tests',), 'exec', 'verify',
                    budget_limits={'max_requests': 8, 'max_rounds': 8, 'max_total_tokens': 60000,
                                   'max_output_tokens': 1024, 'request_timeout': 30, 'task_timeout': 300},
                    skill_refs=(selected.reference_id,) if selected else (), memory_refs=(memory_ref,) if memory_ref else ())
    handle = prepare_workspace(snapshot, spec, root / 'tasks', profiles=ProfileCatalog(['exec'], ['verify']))
    store = TaskStore(Database(root / 'facts.sqlite'))
    store.create(spec)
    case_ids = CASE_IDS + ('tests/test_app.py::test_total',) if info['multi'] else CASE_IDS
    baseline_failed = (CASE_IDS[0], 'tests/test_app.py::test_total') if info['multi'] else (CASE_IDS[0],)
    verification = freeze_profile(handle, ExecutionProfile('verify', info['image_id']), case_ids, baseline_failed)
    control = root / task_id
    control.mkdir()
    save(control / 'task.json', spec.to_dict())
    save(control / 'verification.json', asdict(verification))
    batch = [{'tool_name': 'write_file', 'arguments': {'file_path': name, 'content': after.decode()},
              'expected_before_sha256': digest(before)} for name, (before, after) in changes.items()]
    from mendtrace.tasks.controller import ScopedWriteApproval
    for item in batch:
        ScopedWriteApproval(**item)
    save(control / 'approval.json', [batch])
    save(control / 'script.json', {'responses': [{'tool_calls': [
        {'id': 'write-' + str(index), 'name': 'write_file', 'arguments': item['arguments']}
        for index, item in enumerate(batch)]}, {'content': 'candidate ready'}]})
    result = {**info, 'task_id': task_id, 'control': str(control), 'checkout': str(handle.checkout),
              'skill_selection': f'user:diagnose@{selected.content_hash}' if selected else None, 'memory_ref': memory_ref}
    save(control / 'selection.json', result)
    print(json.dumps(result, ensure_ascii=False))
    return result


def inspect(root, task_id):
    store = TaskStore(Database(root / 'facts.sqlite'))
    with store.database.transaction() as connection:
        counts = {table: connection.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]
                  for table in ('tasks', 'events', 'actions', 'llm_attempts', 'approval_requests')}
    print(json.dumps({'task': store.get(task_id), 'counts': counts}, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    create = commands.add_parser('init')
    create.add_argument('--output', type=Path, required=True)
    create.add_argument('--image-id', required=True)
    create.add_argument('--multi', action='store_true')
    task = commands.add_parser('task')
    task.add_argument('--root', type=Path, required=True)
    task.add_argument('--skill', action='store_true')
    task.add_argument('--memory-ref')
    show = commands.add_parser('inspect')
    show.add_argument('--root', type=Path, required=True)
    show.add_argument('--task-id', required=True)
    args = parser.parse_args()
    if args.action == 'init':
        init(args.output, args.image_id, args.multi)
    elif args.action == 'task':
        new_task(args.root.absolute(), args.skill, args.memory_ref)
    else:
        inspect(args.root.absolute(), args.task_id)


if __name__ == '__main__':
    main()
