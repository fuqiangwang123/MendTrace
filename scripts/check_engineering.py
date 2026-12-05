"""Validate the tracked public boundary and all tracked Markdown links."""
import json
import re
import subprocess
from pathlib import Path, PurePosixPath
from urllib.parse import unquote

PRIVATE_ROOTS = {'.agents', '.codex', '.local', '.vscode', '.venv', 'venv', 'incoming_specs',
                 '.mendtrace', '.corecoder', 'profile', 'learning', 'backups', 'dist', 'build', '.tmp'}
PRIVATE_FILES = {'AGENTS.md', 'PLANS.md', 'PROGRESS.md', 'README_CN.md',
                 'scripts/development_guard.py', 'scripts/update_code_metrics.py',
                 'tests/test_development_guard.py', 'tests/test_engineering_queue.py', 'docs/target_architecture.md'}
PRIVATE_DOCS = {'development', 'specs', 'audit', 'decisions', 'user-guide'}
SECRET = re.compile(r'(?:\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|sk-[A-Za-z0-9_-]{32,})\b|-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----)')


def boundary_error(name):
    path = PurePosixPath(name)
    parts = path.parts
    if not parts or path.is_absolute() or '..' in parts:
        return 'invalid archive/index path'
    if (parts[0].casefold() in PRIVATE_ROOTS or name in PRIVATE_FILES
            or (len(parts) > 1 and parts[0] == 'docs' and parts[1] in PRIVATE_DOCS)
            or any(part in {'.agents', '.codex', '.local', '.vscode', '.venv', '__pycache__', '.pytest_cache', '.ruff_cache', '.mypy_cache'} for part in parts)):
        return 'private or generated path'
    leaf = path.name.lower()
    if (leaf == '.env' or (leaf.startswith('.env.') and name != '.env.example')
            or leaf in {'credentials.json', 'id_rsa', 'id_ed25519'}
            or leaf.endswith(('.pyc', '.log', '.db', '.sqlite', '.sqlite3', '.pem', '.key'))):
        return 'credential or runtime state path'
    return None


def public_link_exists(root: Path, resolved: Path) -> bool:
    root = root.resolve()
    return (resolved.is_relative_to(root) and '.local' not in resolved.relative_to(root).parts
            and resolved.exists())


def inspect_tree(contents):
    """Inspect index/archive bytes, so an unstaged edit cannot hide staged secrets."""
    problems = []
    links = 0
    for name, data in contents.items():
        issue = boundary_error(name)
        if issue:
            problems.append(f'{name}: {issue}')
        try:
            value = data.decode('utf-8')
        except UnicodeDecodeError:
            continue
        if SECRET.search(value):
            problems.append(f'{name}: potential credential; review privately')
        if (Path(name).suffix.lower() in {'.md', '.json', '.toml', '.txt', '.yaml', '.yml'}
                and re.search(r'<!-- development-queue -->|\"execution_authorized\"\s*:|GPT-6\.[12] Sol|无人值守开发授权|每轮开发任务', value)):
            problems.append(f'{name}: private development content')
        if not name.endswith('.md'):
            continue
        if re.search(r'[A-Za-z]:[/\\](?:shixi|Users|python)', value):
            problems.append(f'{name}: machine-specific absolute path')
        # Inline/image links and reference definitions, across examples and evals too.
        targets = re.findall(r'\]\(([^)]+)\)', value)
        targets += re.findall(r'^\s*\[[^\]]+\]:\s*(\S+)', value, re.MULTILINE)
        for target in targets:
            target = target.strip().split(' "')[0].strip('<>')
            if re.match(r'^[a-zA-Z][a-zA-Z0-9+.-]*:', target) or target.startswith('#'):
                continue
            target = unquote(target.split('#')[0])
            if not target:
                continue
            links += 1
            parts = []
            for part in (PurePosixPath(name).parent / target).parts:
                if part == '..':
                    if parts and parts[-1] != '..':
                        parts.pop()
                    else:
                        parts.append('..')
                elif part != '.':
                    parts.append(part)
            resolved = '/'.join(parts)
            exists = resolved in contents or any(p.startswith(resolved.rstrip('/') + '/') for p in contents)
            if not exists or boundary_error(resolved):
                problems.append(f'{name}: invalid public link {target}')
    return problems, links


def main():
    root = Path(__file__).resolve().parent.parent
    names = list(filter(None, subprocess.check_output(['git', 'ls-files', '-z'], cwd=root).decode().split('\0')))
    # Batch-read all staged blobs, preserving exact bytes and filenames.
    contents = {}
    for name in names:
        contents[name] = subprocess.check_output(['git', 'show', ':' + name], cwd=root)
    problems, links = inspect_tree(contents)
    # Inspect current tracked working files as well as the commit candidate.
    working = {name: (root / name).read_bytes() for name in names if (root / name).is_file()}
    current, _ = inspect_tree(working)
    problems = sorted(set(problems + current))
    print(json.dumps({'tracked_files': len(names), 'local_links': links, 'problems': problems}, indent=2))
    return int(bool(problems))


if __name__ == '__main__':
    raise SystemExit(main())
