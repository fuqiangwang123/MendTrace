"""Explicit controlled run: offline script or separately authorized product API use."""
import argparse
import json
import os
from pathlib import Path

from ..config import ControlledConfig
from ..evidence.artifacts import ArtifactStore, checked_path
from ..evidence.events import EventSink
from ..evidence.redaction import Redactor
from ..evidence.report import ReportBuilder
from ..execution.doctor import DockerCLI
from ..execution.profiles import load_execution_profiles
from ..llm import LLM, LiteLLM
from ..models.client import BudgetedModelClient
from ..models.protocol import ModelCapabilities
from ..models.scripted import ScriptedModel
from ..models.single import SingleAttemptModel
from ..paths import state_home
from ..repository.git import git
from ..repository.workspace import load_workspace
from ..runtime.budget import BudgetManager
from ..storage.database import Database
from ..verification.contracts import VerificationProfile
from .controller import ScopedWriteApproval, TaskController
from .lifecycle import StateConflict
from .spec import _unique_object, canonical_json
from .store import TaskStore


def document(path, limit=1024 * 1024):
    path = checked_path(Path(path).absolute())
    with path.open('rb') as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError('trusted control document exceeds limit')
    value = json.loads(raw, object_pairs_hook=_unique_object)
    canonical_json(value)
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(prog='mendtrace task run')
    parser.add_argument('--task-id', required=True)
    parser.add_argument('--managed-root', type=Path, default=state_home() / 'tasks')
    parser.add_argument('--database', type=Path, required=True)
    parser.add_argument('--profiles', type=Path, required=True)
    parser.add_argument('--verification-profile', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True, help='New private evidence directory; never uploads')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--script', type=Path, help='Explicit offline responses; never executes a script')
    mode.add_argument('--allow-api', action='store_true', help='Explicit product API authorization; may incur provider costs')
    parser.add_argument('--model')
    parser.add_argument('--env-file', type=Path)
    parser.add_argument('--approval-plan', type=Path, help='Explicit exact native-write intentions; no global yes')
    parser.add_argument('--max-candidates', type=int, default=3)
    parser.add_argument('--docker-executable')
    parser.add_argument('--docker-endpoint')
    parser.add_argument('--index-tools', action='store_true', help='Explicitly enable current-source read-only symbol lookup')
    parser.add_argument('--memory',action='append',default=[],help='Explicit pinned reference matching frozen memory_refs')
    parser.add_argument('--repo-map-tokens', type=int, default=0, help='Explicit optional RepoMap allocation; zero disables scanning')
    parser.add_argument('--skill', action='append', default=[], help='Explicit qualified-name@hash, matching frozen skill_refs')
    parser.add_argument('--skill-user-root', type=Path)
    parser.add_argument('--skill-project-root', type=Path)
    args = parser.parse_args(argv)
    try:
        handle = load_workspace(args.managed_root, args.task_id)
        source = Path(git(handle.cache, 'config', '--get', 'remote.origin.url').decode('utf-8').strip()).absolute()
        for value in (args.profiles, args.verification_profile, args.approval_plan, args.database, args.env_file):
            if value is not None and (value.absolute().is_relative_to(source) or value.absolute().is_relative_to(handle.root)):
                raise StateConflict('trusted control inputs must remain outside target source and task')
        output = checked_path(args.output.absolute())
        if output.exists() or output.is_relative_to(handle.root) or output.is_relative_to(source) or args.database.absolute().is_relative_to(output):
            raise StateConflict('new evidence directory outside live source/state required')
        if not args.database.is_file():
            raise StateConflict('register the frozen task database before running')
        execution = load_execution_profiles(args.profiles)
        verification = VerificationProfile.from_dict(document(args.verification_profile, 65536))
        registered = load_execution_profiles(args.profiles, kind='verification')
        if registered.get(verification.id) != verification.execution:
            raise StateConflict('verification catalog and frozen profile differ')
        config = None
        if args.script:
            if args.env_file or args.model:
                raise ValueError('offline script does not load API configuration')
            provider, model_name = ScriptedModel.from_file(args.script), 'scripted-repair'
        else:
            if not args.model and not os.environ.get('MENDTRACE_MODEL'):
                raise ValueError('explicit API model required')
            config = ControlledConfig.from_env(env_file=args.env_file, overrides={'model': args.model} if args.model else {})
            if not config.api_key:
                raise ValueError('explicit controlled API credential required')
            provider_class = LLM if config.provider == 'openai' else LiteLLM
            provider = SingleAttemptModel(provider_class(config.model, config.api_key,
                                                         base_url=config.base_url or 'https://api.openai.com/v1'),
                                           output_parameter=config.output_parameter,
                                           thinking_mode=config.thinking_mode)
            model_name = config.model
        database = Database(args.database)
        redactor = Redactor([config.api_key] if config else [])
        store = TaskStore(database, events=EventSink(database, redactor=redactor))
        spec = store.spec(args.task_id)
        additions = ()
        if args.skill:
            from ..skills.context import SkillContextProvider
            roots = {name: path for name, path in [('user', args.skill_user_root), ('project', args.skill_project_root)] if path is not None}
            additions = SkillContextProvider(roots, args.skill)(store, handle)
        elif spec.skill_refs or args.skill_user_root or args.skill_project_root:
            raise ValueError('explicit pinned skill selection matching frozen skill_refs required')
        client = BudgetedModelClient(BudgetManager(store, args.task_id), provider, model_name,
                                      capabilities=ModelCapabilities(context_window=config.max_context_tokens if config else 128000),
                                      allow_api=args.allow_api, fallback_models=config.fallback_models if config else ())
        plan = document(args.approval_plan) if args.approval_plan else []
        if not isinstance(plan, list) or any(not isinstance(batch, list) for batch in plan):
            raise ValueError('bounded explicit approval batches required')
        approvals = tuple(tuple(ScopedWriteApproval(**item) for item in batch) for batch in plan)
        controller = TaskController(store, handle, client, execution[spec.execution_profile_id], verification,
                                    cli=DockerCLI(executable=args.docker_executable, endpoint=args.docker_endpoint),
                                    max_candidates=args.max_candidates, approval_plan=approvals, context_additions=additions,
                                    index_tools=args.index_tools, repo_map_tokens=args.repo_map_tokens,memory_refs=args.memory)
        result = controller.run()
        artifacts = ArtifactStore(database, database.path.parent / 'artifacts', events=store.events, redactor=redactor)
        bundle = ReportBuilder(store, artifacts).build(args.task_id, output, handle=handle)
        verdict = json.loads(bundle.result.read_text(encoding='utf-8'))['verdict']
        print(json.dumps({**result, 'verdict': verdict, 'report': str(bundle.output)}, ensure_ascii=False))
        return 0 if verdict == 'verified' else 2
    except Exception as error:  # noqa: BLE001
        print(json.dumps({'error': type(error).__name__, 'reason': 'controlled_run_failed; inspect persisted task and evidence'}))
        return 2
