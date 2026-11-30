"""Validate public documentation links, specification identity and dependency DAG."""
import json
import re
from pathlib import Path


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
                if not resolved.is_relative_to(root) or ".local" in resolved.parts or not resolved.exists():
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
    print(json.dumps({"documents": len(documents), "local_links": link_count, "specifications": len(specs),
                      "dependency_edges": edges, "problems": problems}, ensure_ascii=False, indent=2))
    return int(bool(problems))


if __name__ == "__main__":
    raise SystemExit(main())
