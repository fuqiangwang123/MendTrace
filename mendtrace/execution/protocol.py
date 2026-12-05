"""Bounded, strict Worker messages; only control-plane code creates operation requests."""
import json
import re
from dataclasses import dataclass

from ..tasks.spec import _unique_object, identifier, path_allowed, relative_path

MAX_PROTOCOL_BYTES = 1024 * 1024
HASH = re.compile(r'[0-9a-f]{64}\Z')
FILE_OPERATIONS = frozenset({'read_file', 'write_file', 'edit_file', 'glob', 'grep'})


@dataclass(frozen=True)
class WorkerScope:
    allowed_write_files: tuple[str, ...]
    allowed_write_dirs: tuple[str, ...]
    protected_paths: tuple[str, ...]

    def __post_init__(self):
        for name in ('allowed_write_files', 'allowed_write_dirs', 'protected_paths'):
            values = getattr(self, name)
            if not isinstance(values, (list, tuple)) or len(values) > 1024:
                raise ValueError('bounded worker path scope required')
            object.__setattr__(self, name, tuple(relative_path(path) for path in values))

    def allows(self, name):
        return path_allowed(name, self.allowed_write_files, self.allowed_write_dirs, self.protected_paths)


def parse_request(raw):
    if not isinstance(raw, bytes) or len(raw) > MAX_PROTOCOL_BYTES:
        raise ValueError('bounded worker byte message required')
    try:
        request = json.loads(raw, object_pairs_hook=_unique_object)
        required = {'schema_version', 'task_id', 'input_hash', 'action_id', 'tool_call_id', 'tool_name', 'arguments',
                    'scope', 'expected_sha256', 'created_placeholder'}
        if not isinstance(request, dict) or set(request) != required or type(request['schema_version']) is not int or request['schema_version'] != 1:
            raise ValueError
        for key in ('task_id', 'action_id', 'tool_call_id'):
            identifier(request[key])
        if (request['tool_name'] not in FILE_OPERATIONS or not isinstance(request['arguments'], dict)
                or not isinstance(request['input_hash'], str) or not HASH.fullmatch(request['input_hash'])
                or type(request['created_placeholder']) is not bool
                or request['expected_sha256'] is not None and (not isinstance(request['expected_sha256'], str)
                                                              or not HASH.fullmatch(request['expected_sha256']))):
            raise ValueError
        request['scope'] = WorkerScope(**request['scope'])
        return request
    except (ValueError, TypeError, KeyError):
        raise ValueError('invalid worker protocol; input contents withheld') from None
