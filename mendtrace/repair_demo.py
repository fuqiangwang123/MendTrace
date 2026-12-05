"""Known synthetic patch demonstrates the protocol, never real-model repair ability."""
import argparse
import json
import uuid
from pathlib import Path

from .evidence.artifacts import checked_path
from .evidence.report import ReportBuilder
from .execution.doctor import DockerCLI
from .execution.profiles import ExecutionProfile
from .llm import LLMResponse, ToolCall
from .models.client import BudgetedModelClient
from .models.scripted import ScriptedModel
from .paths import state_home
from .repository.git import git, inspect_repository
from .repository.workspace import prepare_workspace
from .runtime.budget import BudgetManager
from .storage.database import Database
from .tasks.controller import ScopedWriteApproval, TaskController
from .tasks.spec import ProfileCatalog, TaskSpec, digest
from .tasks.store import TaskStore
from .verification.integrity import freeze_profile

SOURCE = b'def add(a, b):\n    return a - b\n'
PATCHED = b'def add(a, b):\n    return a + b\n'
TESTS = b'from src.app import add\n\ndef test_bug():\n    assert add(2, 3) == 5\n\ndef test_regression():\n    assert add(0, 0) == 0\n'
CASE_IDS = ('tests/test_app.py::test_bug', 'tests/test_app.py::test_regression')


def run_demo(output, image_id, *, cli=None):
    """Create only a new app-owned fixture; never commit or push a user's repo."""
    cli = cli or DockerCLI()
    execution = ExecutionProfile('exec', image_id)
    root = checked_path(Path(output).absolute())
    root.parent.mkdir(parents=True, exist_ok=True)
    root.mkdir()
    source = root / 'source'
    git(None, 'init', str(source))
    (source / 'src').mkdir()
    (source / 'tests').mkdir()
    (source / 'src/app.py').write_bytes(SOURCE)
    (source / 'tests/test_app.py').write_bytes(TESTS)
    git(source, 'add', '.')
    git(source, '-c', 'user.name=MendTrace fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-m', 'synthetic baseline')
    sha = git(source, 'rev-parse', 'HEAD').decode().strip()
    snapshot = inspect_repository(source, sha)
    spec = TaskSpec('SYN-D01-' + uuid.uuid4().hex[:8], 'local_issue', 'Repair add without modifying the fixed tests.',
                    snapshot.repository_id, sha, ('src/app.py',), (), ('tests',), 'exec', 'verify')
    handle = prepare_workspace(snapshot, spec, root / 'tasks', profiles=ProfileCatalog(frozenset({'exec'}), frozenset({'verify'})))
    store = TaskStore(Database(root / 'facts.sqlite'))
    store.create(spec)
    verification = freeze_profile(handle, ExecutionProfile('verify', image_id), CASE_IDS, (CASE_IDS[0],))
    arguments = {'file_path': 'src/app.py', 'content': PATCHED.decode()}
    script = ScriptedModel([LLMResponse(tool_calls=[ToolCall('synthetic-edit', 'write_file', arguments)]), LLMResponse(content='candidate ready')])
    model = BudgetedModelClient(BudgetManager(store, spec.task_id), script, 'scripted-repair')
    controller = TaskController(store, handle, model, execution, verification, cli=cli,
                                approval_plan=((ScopedWriteApproval('write_file', arguments, digest(SOURCE)),),))
    result = controller.run()
    assert controller.verifier is not None
    report = ReportBuilder(store, controller.verifier.artifacts).build(spec.task_id, root / 'report', handle=handle)
    verdict = json.loads(report.result.read_text(encoding='utf-8'))['verdict']
    return {**result, 'verdict': verdict, 'report': str(report.output), 'case_id': 'SYN-D01',
            'evaluation_kind': 'scripted_synthetic_protocol_demo', 'real_model_effect_measured': False}


def main(argv=None):
    parser = argparse.ArgumentParser(prog='mendtrace demo repair')
    parser.add_argument('--case', choices=['SYN-D01'], default='SYN-D01')
    parser.add_argument('--scripted', action='store_true', required=True)
    parser.add_argument('--image-id', required=True, help='Actual immutable prebuilt executor sha256 ID')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--docker-executable')
    parser.add_argument('--docker-endpoint')
    args = parser.parse_args(argv)
    try:
        output = args.output or state_home() / 'repair-demos' / uuid.uuid4().hex
        result = run_demo(output, args.image_id, cli=DockerCLI(executable=args.docker_executable, endpoint=args.docker_endpoint))
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result['verdict'] == 'verified' else 2
    except Exception as error:  # noqa: BLE001
        print(json.dumps({'error': type(error).__name__, 'reason': 'synthetic_demo_failed; preserve output and inspect local evidence'}))
        return 2
