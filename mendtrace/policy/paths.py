"""Canonical virtual repository paths and optimistic execution preconditions."""
import os

from ..repository.git import linked, unlinked_path
from ..tasks.spec import digest, intrinsic_protected, relative_path


class PolicyDenied(ValueError):
    """Operation rejected before invoking the registered backend."""


def protected_write(name):
    parts = name.casefold().split('/')
    return (any(part in {'tests', 'test', '.github', 'runner', 'runners'} for part in parts)
            or parts[-1] in {'pyproject.toml', 'pytest.ini', 'tox.ini', 'setup.cfg', 'conftest.py', 'runner.py', 'dockerfile'}
            or parts[-1].startswith('test_') or parts[-1].endswith('_test.py'))


class PathMapper:
    def __init__(self, handle, spec):
        self.handle = handle
        self.spec = spec

    def resolve(self, name, *, write=False, directory=False, allow_file=False):
        if name == '.' and directory and not write:
            target = self.handle.checkout
        else:
            relative_path(name)
            if intrinsic_protected(name):
                raise PolicyDenied('protected_resource')
            if write and (protected_write(name) or not self.spec.allows(name)):
                raise PolicyDenied('outside_write_scope')
            target = self.handle.checkout / name
        unlinked_path(target)
        if not target.absolute().is_relative_to(self.handle.checkout):
            raise PolicyDenied('path_escape')
        # Windows/macOS aliases must not silently reinterpret the approved spelling.
        current = self.handle.checkout
        for part in target.relative_to(self.handle.checkout).parts:
            if current.is_dir():
                aliases = [entry.name for entry in current.iterdir() if entry.name.casefold() == part.casefold()]
                if aliases and aliases != [part]:
                    raise PolicyDenied('case_alias')
            current /= part
        if linked(target) or (target.is_file() and target.stat().st_nlink > 1):
            raise PolicyDenied('linked_resource')
        if directory and target.exists() and not target.is_dir() and not (allow_file and target.is_file()):
            raise PolicyDenied('expected_directory')
        if not directory and target.exists() and not target.is_file():
            raise PolicyDenied('expected_file')
        return target

    def precondition(self, name):
        target = self.resolve(name, write=True)
        if target.is_file():
            return {'sha256': digest(target.read_bytes()), 'mode': target.stat().st_mode & 0o777 if os.name != 'nt' else None}
        return {'sha256': None, 'mode': None}

    def tree_precondition(self):
        from ..execution.paths import tree_fingerprint
        return {'sha256': tree_fingerprint(self.handle)}


def check_glob(pattern):
    if (not isinstance(pattern, str) or not pattern or pattern.startswith('/')
            or '\\' in pattern or ':' in pattern or '..' in pattern.split('/')
            or any(ord(char) < 32 or ord(char) == 127 for char in pattern)):
        raise PolicyDenied('escaping_pattern')
