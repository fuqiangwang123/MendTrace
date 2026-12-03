"""Validate public documentation links, specification identity and dependency DAG."""
import json
import re
import subprocess
from pathlib import Path


def dependency_ready(task: dict, dependency: dict, feature_acceptance=None) -> bool:
    """Local acceptance releases only same-feature work; cross-feature gates stay remote."""
    accepted = dependency.get("status") in {"COMPLETED", "LOCAL_COMPLETED"}
    if not accepted:
        return False
    if task.get("feature") == dependency.get("feature"):
        return True
    if feature_acceptance is None:
        return dependency.get("status") == "COMPLETED"  # Legacy queue/checkpoint semantics.
    if dependency.get("id") == "F003.5":
        record = feature_acceptance.get("F003", {})
        return record.get("status") == "COMPLETED" or record.get("foundation", {}).get("status") == "COMPLETED"
    return feature_acceptance.get(dependency.get("feature"), {}).get("status") == "COMPLETED"


def completion_errors(task: dict, by_id: dict, feature_acceptance=None) -> list[str]:
    """Validate recorded release gates; actual CI/remote evidence is checked by the workflow."""
    if task["status"] not in {"COMPLETED", "LOCAL_COMPLETED"}:
        return []
    errors = []
    if not task["evidence"] or not re.fullmatch(r"[0-9a-f]{40}", task.get("commit_sha") or ""):
        errors.append("completed task lacks evidence/full commit SHA")
    if task["status"] == "COMPLETED" and (task.get("ci_status") != "SUCCESS" or task.get("backup_status") != "PUSH_VERIFIED"):
        errors.append("completed task lacks successful CI/verified backup")
    if any(not dependency_ready(task, by_id.get(dependency, {}), feature_acceptance) for dependency in task["depends_on"]):
        errors.append("completed task has unfinished dependency")
    return [f"{message} {task['id']}" for message in errors]


def feature_completion_errors(feature, record, tasks, graph, feature_acceptance, *, foundation=False):
    errors = []
    if record.get("status") not in {"PENDING", "IN_PROGRESS", "BLOCKED", "REVIEW_REQUIRED", "COMPLETED"}:
        errors.append(f"invalid feature acceptance state {feature}")
    if record.get("status") != "COMPLETED":
        return errors
    members = [task for task in tasks if task["feature"] == feature]
    if foundation:
        members = [task for task in members if task["id"] != "F003.6"]
    if not members or any(task["status"] not in {"COMPLETED", "LOCAL_COMPLETED"} for task in members):
        errors.append(f"feature has unfinished subtasks {feature}")
    if (not record.get("evidence") or not re.fullmatch(r"[0-9a-f]{40}", record.get("commit_sha") or "")
            or record.get("ci_status") != "SUCCESS" or record.get("backup_status") != "PUSH_VERIFIED"):
        errors.append(f"feature lacks remote acceptance evidence {feature}")
    if any(not (feature_acceptance.get(dependency, {}).get("status") == "COMPLETED"
                or (dependency == "F003" and feature_acceptance.get("F003", {}).get("foundation", {}).get("status") == "COMPLETED"))
           for dependency in graph.get(feature, [])):
        errors.append(f"feature has unaccepted dependency {feature}")
    return errors


def public_link_exists(root: Path, resolved: Path) -> bool:
    """Private directories are relative to the repository, not its host parent."""
    return (resolved.is_relative_to(root) and ".local" not in resolved.relative_to(root).parts
            and resolved.exists())


def main():
    root = Path(__file__).resolve().parent.parent
    problems = []
    documents = list(root.glob("*.md")) + list((root / "docs").rglob("*.md"))
    link_count = 0
    for document in documents:
        text = document.read_text(encoding="utf-8")
        for target in re.findall(r"\]\(([^)]+)\)", text):
            if "://" in target or target.startswith("#"):
                continue
            target = target.split("#")[0]
            if target:
                link_count += 1
                resolved = (document.parent / target).resolve()
                if not public_link_exists(root, resolved):
                    problems.append(f"{document.relative_to(root)}: invalid public link {target}")
        if re.search(r"[A-Za-z]:[/\\](?:shixi|Users|python)", text):
            problems.append(f"{document.relative_to(root)}: machine-specific absolute path")
    specs = sorted((root / "docs/specs").glob("F*.md"))
    expected = {f"F{index:03d}" for index in range(1, 13)}
    if {spec.name.split("-")[0] for spec in specs} != expected:
        problems.append("specification IDs differ from confirmed F001-F012")
    for spec in specs:
        text = spec.read_text(encoding="utf-8")
        if len(re.findall(r"^## ", text, re.MULTILINE)) != 26:
            problems.append(f"{spec.name}: expected complete 26-section specification")
        feature = spec.name.split("-")[0]
        if any(f"{feature}-A{number}" not in text for number in range(1, 5)):
            problems.append(f"{spec.name}: missing numbered acceptance criteria")
    dependencies = (root / "docs/development/feature_dependencies.md").read_text(encoding="utf-8")
    matched = re.search(r"<!-- stage7-dependencies -->\s*```json\s*(.*?)```", dependencies, re.DOTALL)
    if not matched:
        problems.append("missing canonical dependency JSON")
        graph = {}
    else:
        graph = json.loads(matched.group(1))
    visited = set()
    pending = set()

    def visit(feature):
        if feature in pending:
            problems.append(f"dependency cycle at {feature}")
            return
        if feature in visited:
            return
        if feature not in graph:
            problems.append(f"unknown dependency {feature}")
            return
        pending.add(feature)
        for dependency in graph[feature]:
            visit(dependency)
        pending.remove(feature)
        visited.add(feature)

    for feature in graph:
        visit(feature)
    edges = sum(map(len, graph.values()))
    if set(graph) != expected or edges != 38:
        problems.append("dependency graph differs from confirmed 12 features / 38 direct edges")
    target = (root / "docs/target_architecture.md").read_text(encoding="utf-8")
    if target.count("```mermaid") != 6:
        problems.append("target architecture must retain the six confirmed diagrams")
    for path in (root / ".vscode").glob("*.json"):
        json.loads(path.read_text(encoding="utf-8"))

    # The queue expands the confirmed feature graph; it must not create a
    # parallel numbering system or cycles around F003's deferred integration.
    queue_text = (root / "docs/development/task_index.md").read_text(encoding="utf-8")
    queue_match = re.search(r"<!-- development-queue -->\s*```json\s*(.*?)```", queue_text, re.DOTALL)
    tasks = []
    if not queue_match:
        problems.append("missing canonical development queue")
    else:
        queue = json.loads(queue_match.group(1))
        tasks = queue["tasks"]
        feature_acceptance = queue.get("feature_acceptance")
        if feature_acceptance is not None:
            if not isinstance(feature_acceptance, dict) or set(feature_acceptance) != expected:
                problems.append("feature acceptance must retain exactly F001-F012")
                feature_acceptance = {}
            for feature, record in feature_acceptance.items():
                problems.extend(feature_completion_errors(feature, record, tasks, graph, feature_acceptance))
                if feature == "F003" and "foundation" in record:
                    problems.extend(feature_completion_errors(feature, record["foundation"], tasks, graph,
                                                              feature_acceptance, foundation=True))
        by_id = {task["id"]: task for task in tasks}
        if len(by_id) != len(tasks):
            problems.append("duplicate development task ID")
        states = {"PENDING", "IN_PROGRESS", "BLOCKED", "REVIEW_REQUIRED", "COMPLETED", "LOCAL_COMPLETED"}
        seen, active = set(), set()

        def visit_task(task_id):
            if task_id in active:
                problems.append(f"development queue cycle at {task_id}")
                return
            if task_id in seen:
                return
            if task_id not in by_id:
                problems.append(f"unknown task dependency {task_id}")
                return
            active.add(task_id)
            for dependency in by_id[task_id]["depends_on"]:
                visit_task(dependency)
            active.remove(task_id)
            seen.add(task_id)

        for task in tasks:
            visit_task(task["id"])
            if task["feature"] not in expected or not task["id"].startswith(task["feature"] + "."):
                problems.append(f"noncanonical feature/task ID {task['id']}")
            if task["status"] not in states or task["requested_effort"] not in {"Low", "Medium", "High", "Extra High"}:
                problems.append(f"invalid task state/effort {task['id']}")
            if not isinstance(task["execution_authorized"], bool):
                problems.append(f"invalid execution authorization {task['id']}")
            specification = (root / task["spec"]).resolve()
            if not specification.is_relative_to(root / "docs/specs") or not specification.is_file():
                problems.append(f"invalid task specification {task['id']}")
            problems.extend(completion_errors(task, by_id, feature_acceptance))

    # A filename guard complements local Gitleaks; this is not a content scan.
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=root).decode("utf-8").split("\0")
    private_parts = {".local", ".venv", "venv", "__pycache__", ".pytest_cache", ".ruff_cache",
                     "incoming_specs", ".mendtrace", ".corecoder", "node_modules", ".tmp"}
    for name in filter(None, tracked):
        parts = Path(name).parts
        filename = Path(name).name.lower()
        if (private_parts.intersection(part.casefold() for part in parts)
                or parts[0].casefold() in {"profile", "learning", "backups", "dist", "build"}
                or filename == ".env" or (filename.startswith(".env.") and name != ".env.example")
                or filename in {"id_rsa", "id_ed25519", "credentials.json"}
                or filename.endswith((".pyc", ".log", ".db", ".sqlite", ".sqlite3", ".pem", ".key"))):
            problems.append(f"private-state entry tracked: {name}")
    print(json.dumps({"documents": len(documents), "local_links": link_count, "specifications": len(specs),
                      "dependency_edges": edges, "development_subtasks": len(tasks),
                      "problems": problems}, ensure_ascii=False, indent=2))
    return int(bool(problems))


if __name__ == "__main__":
    raise SystemExit(main())
