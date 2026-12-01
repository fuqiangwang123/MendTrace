"""Offline task admission/workspace CLI. It does not run an agent or tests."""
import argparse
import json
from pathlib import Path

from .paths import state_home
from .repository.git import RepositoryError, inspect_repository
from .repository.patch import build_patch
from .repository.workspace import cleanup_workspace, load_workspace, prepare_workspace
from .tasks.spec import TaskSpecError, load_profile_catalog, load_task_spec


def main(argv=None):
    parser = argparse.ArgumentParser(prog="mendtrace task", description="Offline task inputs and owned Git workspaces")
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
    for name in ("create", "show", "export", "cleanup"):
        sub = create if name == "create" else actions.add_parser(name)
        sub.add_argument("--managed-root", type=Path, default=state_home() / "tasks")
        if name != "create":
            sub.add_argument("--task-id", required=True)
        if name == "export":
            sub.add_argument("--preview", action="store_true", help="Print full patch after exporting its hashed artifact")
    args = parser.parse_args(argv)
    try:
        if args.action == "validate":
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
    except (TaskSpecError, RepositoryError, OSError, UnicodeError) as error:
        print(json.dumps({"error": type(error).__name__, "message": str(error) if isinstance(error, ValueError) else "local I/O failed"}))
        raise SystemExit(2) from None
