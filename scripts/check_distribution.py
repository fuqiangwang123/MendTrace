"""Check distribution contents for accidentally packaged private state."""
import tarfile
import zipfile
from pathlib import Path, PurePosixPath


def main():
    root = Path(__file__).resolve().parent.parent
    archives = sorted((root / "dist").glob("*.tar.gz")) + sorted((root / "dist").glob("*.whl"))
    if not archives:
        raise SystemExit("Build distributions before checking their contents")
    private_parts = {".agents", ".codex", "incoming_specs", "profile", "learning", ".local", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache", ".mendtrace", ".corecoder"}
    required = {"scripts/check_engineering.py", "scripts/check_distribution.py", "requirements/dev-windows-py311.txt", "PROGRESS.md",
                "docker/Dockerfile.executor"}
    for path in archives:
        if path.suffix == ".whl":
            with zipfile.ZipFile(path) as archive:
                names = archive.namelist()
            relative_names = names
        else:
            with tarfile.open(path) as archive:
                names = archive.getnames()
            relative_names = [str(PurePosixPath(*PurePosixPath(name).parts[1:])) for name in names]
            missing = required.difference(relative_names)
            if missing:
                raise SystemExit(f"{path.name}: missing public files: {sorted(missing)}")
        for name in relative_names:
            parts = PurePosixPath(name).parts
            if private_parts.intersection(parts) or PurePosixPath(name).name == ".env" or name.endswith(".pyc"):
                raise SystemExit(f"{path.name}: private entry: {name}")
            if PurePosixPath(name).name.startswith(".env.") and name != ".env.example":
                raise SystemExit(f"{path.name}: unexpected environment file: {name}")
        print(f"{path.name}: {len(names)} entries; private-state exclusion passed")


if __name__ == "__main__":
    main()
