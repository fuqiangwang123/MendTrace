"""Inspect every sdist/wheel member and require the complete product payload."""
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engineering import SECRET, boundary_error, inspect_tree


def product_sources(root):
    """Bind release checks to the staged product, including in a dirty workspace."""
    if (root / '.git').exists():
        names = subprocess.check_output(['git', 'ls-files', '-z', '--', 'mendtrace'], cwd=root).decode().split('\0')
        return {name: subprocess.check_output(['git', 'cat-file', '--filters', ':' + name], cwd=root) for name in names if name}
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in (root / 'mendtrace').rglob('*')
            if p.is_file() and '__pycache__' not in p.parts and not p.name.endswith('.pyc')}


def main():
    root = Path(__file__).resolve().parent.parent
    archives = sorted((root / 'dist').glob('*.tar.gz')) + sorted((root / 'dist').glob('*.whl'))
    if not any(p.suffix == '.whl' for p in archives) or not any(p.name.endswith('.tar.gz') for p in archives):
        raise SystemExit('Build both sdist and wheel before inspecting distributions')
    required = {'README.md', 'CONTRIBUTING.md', 'LICENSE', 'UPSTREAM.md', 'THIRD_PARTY_NOTICES.md',
                'scripts/check_engineering.py', 'scripts/check_distribution.py', 'docker/Dockerfile.executor',
                'docs/usage.md', 'requirements/dev-windows-py311.txt'}
    sources = product_sources(root)
    for path in archives:
        if path.suffix == '.whl':
            with zipfile.ZipFile(path) as archive:
                contents = {name: archive.read(name) for name in archive.namelist() if not name.endswith('/')}
            unexpected = [name for name in contents if not name.startswith('mendtrace/') and '.dist-info/' not in name]
            if unexpected:
                raise SystemExit(f'{path.name}: unexpected wheel payload {unexpected}')
            for legal in ('LICENSE', 'UPSTREAM.md', 'THIRD_PARTY_NOTICES.md'):
                if not any(name.endswith('/' + legal) for name in contents):
                    raise SystemExit(f'{path.name}: missing {legal}')
        else:
            with tarfile.open(path) as archive:
                contents = {}
                for member in archive.getmembers():
                    if member.issym() or member.islnk():
                        raise SystemExit(f'{path.name}: linked archive member')
                    if member.isfile():
                        relative = str(PurePosixPath(*PurePosixPath(member.name).parts[1:]))
                        contents[relative] = archive.extractfile(member).read()
            missing = required.difference(contents)
            if missing:
                raise SystemExit(f'{path.name}: missing public files {sorted(missing)}')
        for name, data in contents.items():
            if SECRET.search(data.decode('utf-8', errors='replace')):
                raise SystemExit(f'{path.name}: potential credential in {name}; review privately')
        allowed_notices = {'mendtrace/_notices/UPSTREAM.md', 'mendtrace/_notices/THIRD_PARTY_NOTICES.md'}
        unexpected_product = {name for name in contents if name.startswith('mendtrace/')} - set(sources) - allowed_notices
        if unexpected_product:
            raise SystemExit(f'{path.name}: untracked product payload {sorted(unexpected_product)}')
        for name, expected in sources.items():
            if contents.get(name) != expected:
                raise SystemExit(f'{path.name}: missing or changed product resource {name}')
        if path.suffix != '.whl':
            problems, _ = inspect_tree(contents)
        else:
            problems = [f'{name}: {boundary_error(name)}' for name in contents if boundary_error(name)]
        if problems:
            raise SystemExit('\n'.join(problems))
        print(f'{path.name}: {len(contents)} files; complete product and public boundary verified')


if __name__ == '__main__':
    main()
