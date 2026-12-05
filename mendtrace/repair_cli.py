"""Offline task admission/workspace CLI. It does not run an agent or tests."""
import argparse
import json
import sys
import uuid
from pathlib import Path

from .evidence.artifacts import ArtifactStore, EvidenceError
from .evidence.report import ReportBuilder
from .execution.doctor import ExecutionUnavailable
from .paths import state_home
from .policy.approvals import ApprovalService
from .repository.git import RepositoryError, inspect_repository
from .repository.patch import build_patch
from .repository.workspace import cleanup_workspace, load_workspace, prepare_workspace, verify_handle
from .storage.database import Database, StorageError
from .tasks.lifecycle import StateConflict
from .tasks.recovery import RecoveryService, inspect_session_checkpoint
from .tasks.spec import TaskSpecError, load_profile_catalog, load_task_spec
from .tasks.store import TaskStore


def main(argv=None):
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments and arguments[0] == 'run':
        from .tasks.run_cli import main as run_main
        return run_main(arguments[1:])
    parser = argparse.ArgumentParser(prog="mendtrace task", description="Task inputs and owned Git workspaces",
                                     epilog="Controlled repair: mendtrace task run --help; requires fixed Docker profiles and explicit model mode.")
    actions = parser.add_subparsers(dest="action", required=True)
    validate = actions.add_parser("validate", help="Validate the task contract; optionally resolve trusted profile IDs")
    validate.add_argument("--spec", type=Path, required=True)
    validate.add_argument("--profiles", type=Path)
    inspect = actions.add_parser("inspect", help="Read-only source admission and repository identity")
    inspect.add_argument("--repo", type=Path, required=True)
    inspect.add_argument("--commit", required=True)
    inspect.add_argument("--ignore-dirty", action="store_true")
    create = actions.add_parser("create", help="Create an owned detached worktree from a fixed commit")
    create.add_argument("--spec", type=Path, required=True)
    create.add_argument("--repo", type=Path, required=True)
    create.add_argument("--profiles", type=Path, required=True, help="Explicit trusted control-plane catalog, never target policy")
    create.add_argument("--ignore-dirty", action="store_true")
    approve = actions.add_parser('approve', help='Record an explicit scoped decision; never starts execution')
    approve.add_argument('--request-id', required=True)
    approve.add_argument('--decision', choices=['approved', 'denied'], required=True)
    approve.add_argument('--database', type=Path, required=True)
    for name in ("create", "show", "export", "cleanup", "register", "cancel", "resume", "approvals"):
        sub = create if name == "create" else actions.add_parser(name)
        sub.add_argument("--managed-root", type=Path, default=state_home() / "tasks")
        if name != "create":
            sub.add_argument("--task-id", required=True)
        if name == "export":
            sub.add_argument("--preview", action="store_true", help="Print full patch after exporting its hashed artifact")
            sub.add_argument('--output', type=Path, help='New report directory; never overwrite existing output')
            sub.add_argument('--artifact-root', type=Path, help='Explicit trusted artifact store used during capture')
        if name in ("register", "cancel", "resume", "show", "approvals", "export"):
            sub.add_argument("--database", type=Path, required=name not in {"show", "export"}, help="Explicit trusted control-plane SQLite file")
        if name == "resume":
            mode = sub.add_mutually_exclusive_group(required=True)
            mode.add_argument("--inspect", action="store_true", help="Inspect only; never replay an unconfirmed action")
            mode.add_argument('--retry-readonly', action='store_true', help='Recover confirmed native reads only; never executes a tool or model')
            sub.add_argument('--expected-version', type=int)
            sub.add_argument('--candidate-hash')
            sub.add_argument('--docker-executable')
            sub.add_argument('--docker-endpoint')
    args = parser.parse_args(argv)
    if args.action == 'export' and args.output and (not args.database or not args.artifact_root):
        parser.error('report export requires explicit --database and --artifact-root')
    if args.action == 'resume':
        if args.retry_readonly and (args.expected_version is None or not args.candidate_hash):
            parser.error('read-only recovery requires explicit --expected-version and --candidate-hash')
        if args.inspect and (args.expected_version is not None or args.candidate_hash is not None):
            parser.error('recovery preconditions require --retry-readonly')
    try:
        if args.action == 'export' and args.output:
            if not args.database.is_file():
                raise StateConflict('task database does not exist')
            database = Database(args.database)
            store = TaskStore(database)
            artifacts = ArtifactStore(database, args.artifact_root)
            handle = load_workspace(args.managed_root, args.task_id, active=False)
            bundle = ReportBuilder(store, artifacts).build(args.task_id, args.output, handle=handle)
            result = {'task_id': args.task_id, 'output': str(bundle.output),
                      'verdict': json.loads(bundle.result.read_text(encoding='utf-8'))['verdict'], 'execution_started': False}
        elif args.action in {"register", "cancel", "resume", "approve", "approvals"} or (args.action == "show" and args.database):
            handle = None
            if args.action in {"register", "resume"}:
                handle = load_workspace(args.managed_root, args.task_id)
                if args.database.absolute().resolve().is_relative_to(handle.root):
                    raise StateConflict("task database must remain outside the task workspace")
            if args.action != "register" and not args.database.is_file():
                raise StateConflict("task database does not exist; register the frozen task explicitly")
            store = TaskStore(Database(args.database))
            if args.action == 'approve':
                ApprovalService(store.database).decide(args.request_id, approve=args.decision == 'approved')
                result = {'request_id': args.request_id, 'decision': args.decision, 'execution_started': False}
            elif args.action == 'approvals':
                store.get(args.task_id)
                with store.database.transaction() as connection:
                    result = {'task_id': args.task_id, 'requests': [dict(row) for row in connection.execute(
                        'SELECT id,operation_hash,policy_version,scope,state FROM approval_requests WHERE task_id=? ORDER BY id',
                        (args.task_id,))]}
            elif args.action == "register":
                assert handle is not None
                spec, _ = verify_handle(handle)
                store.create(spec)
                result = store.get(args.task_id)
            elif args.action == "cancel":
                result = {"task_id": args.task_id, "cancellation": store.request_cancel(args.task_id)}
            elif args.action == "resume":
                inspector = None
                if args.retry_readonly or args.docker_executable or args.docker_endpoint:
                    from .execution.doctor import DockerCLI
                    from .execution.inspection import DockerRecoveryInspector
                    inspector = DockerRecoveryInspector(store, DockerCLI(executable=args.docker_executable, endpoint=args.docker_endpoint))
                recovery = RecoveryService(store, inspector)
                if args.retry_readonly:
                    lease = recovery.resume(args.task_id, handle, expected_version=args.expected_version,
                                            candidate_hash=args.candidate_hash, owner='recovery-' + uuid.uuid4().hex[:16])
                    store.release_lease(lease)
                    result = {**recovery.inspect(args.task_id, handle), 'recovered_readonly': True,
                              'generation': lease.generation, 'executed_or_replayed_actions': 0}
                else:
                    result = recovery.inspect(args.task_id, handle)
                if inspector is not None:
                    actual = inspector.observe(handle)
                    result['resources'] = {'all_stopped': actual.all_stopped, 'observations': list(actual.observations), 'reason': actual.reason}
                result['session'] = inspect_session_checkpoint(store, args.task_id)
            else:
                result = store.get(args.task_id)
        elif args.action == "validate":
            spec = load_task_spec(args.spec)
            if args.profiles:
                load_profile_catalog(args.profiles).admits(spec)
            result = {"task_id": spec.task_id, "input_hash": spec.input_hash, "base_commit": spec.base_commit,
                      "profiles_resolved": bool(args.profiles)}
        elif args.action == "inspect":
            snapshot = inspect_repository(args.repo, args.commit, ignore_dirty=args.ignore_dirty)
            result = {"repository_id": snapshot.repository_id, "base_commit": snapshot.base_commit,
                      "dirty": snapshot.dirty, "dirty_hash": snapshot.dirty_hash, "files": len(snapshot.tree)}
        elif args.action == "create":
            spec = load_task_spec(args.spec)
            snapshot = inspect_repository(args.repo, spec.base_commit, ignore_dirty=args.ignore_dirty)
            handle = prepare_workspace(snapshot, spec, args.managed_root, profiles=load_profile_catalog(args.profiles))
            result = {"task_id": handle.task_id, "base_commit": handle.base_commit, "input_hash": handle.input_hash,
                      "checkout": str(handle.checkout), "execution_started": False}
        else:
            handle = load_workspace(args.managed_root, args.task_id, active=args.action != "show")
            if args.action == "export":
                artifact = build_patch(handle)
                if args.preview:
                    print(artifact.path.read_text(encoding="utf-8"))
                result = {"path": str(artifact.path), "sha256": artifact.sha256, "changed_paths": artifact.changed_paths}
            elif args.action == "cleanup":
                cleanup_workspace(handle)
                result = {"task_id": handle.task_id, "state": "CLEANED", "artifacts_retained": True}
            else:
                result = {"task_id": handle.task_id, "base_commit": handle.base_commit, "input_hash": handle.input_hash,
                          "checkout": str(handle.checkout),
                          "state": json.loads((handle.root / "owner.json").read_text(encoding="utf-8"))["state"]}
        print(json.dumps(result, ensure_ascii=False))
    except (TaskSpecError, RepositoryError, OSError, UnicodeError, StorageError, StateConflict, EvidenceError, ExecutionUnavailable) as error:
        message = ('trusted Docker observation unavailable' if isinstance(error, ExecutionUnavailable)
                   else str(error) if isinstance(error, ValueError) else 'local I/O failed')
        print(json.dumps({"error": type(error).__name__, "message": message}))
        raise SystemExit(2) from None
