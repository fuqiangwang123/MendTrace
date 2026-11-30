"""Recompute the source-count documentation checked by the inherited tests."""
from pathlib import Path


def net_lines(path: Path) -> int:
    return sum(
        bool(line.strip()) and not line.strip().startswith("#")
        for line in path.read_text(encoding="utf-8").splitlines()
    )


def main():
    root = Path(__file__).resolve().parent.parent
    engine = [root / "mendtrace" / name for name in ("agent.py", "llm.py", "context.py", "session.py")]
    engine += sorted((root / "mendtrace/tools").glob("*.py"))
    package = sorted((root / "mendtrace").rglob("*.py"))
    target = root / "docs/development/code_metrics.md"
    target.write_text(
        "# Source inventory\n\n"
        "Measured source counts, not quality, originality or performance claims. "
        "Recompute with `python scripts/update_code_metrics.py` after package changes.\n\n"
        f"engine-{sum(map(net_lines, engine))}_LoC\n\n"
        f"{len(package)} files; "
        f"{sum(len(path.read_text(encoding='utf-8').splitlines()) for path in package):,} physical lines; "
        f"{sum(map(net_lines, package)):,} net\n\n"
        "Engine: agent/llm/context/session and tools/*.py. Package: mendtrace/**/*.py. "
        "Net excludes blank and comment-only lines; physical includes all lines.\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
