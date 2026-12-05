"""Immutable trusted execution profiles; task documents only reference their IDs."""
import hashlib
import json
import math
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from ..evidence.events import Event
from ..tasks.spec import canonical_json, identifier
from .doctor import IMAGE_ID, ExecutionUnavailable, doctor


@dataclass(frozen=True)
class RegisteredCommand:
    id: str
    argv: tuple[str, ...]

    def __post_init__(self):
        identifier(self.id)
        if (not isinstance(self.argv, (list, tuple)) or not 1 <= len(self.argv) <= 64
                or any(not isinstance(argument, str) or len(argument) > 4096 or '\0' in argument for argument in self.argv)
                or not self.argv[0] or Path(self.argv[0]).name.casefold() in {'sh', 'bash', 'cmd', 'cmd.exe', 'powershell', 'pwsh'}):
            raise ValueError('bounded fixed argv without a shell interpreter required')
        object.__setattr__(self, 'argv', tuple(self.argv))


@dataclass(frozen=True)
class ExecutionProfile:
    id: str
    image_id: str
    commands: tuple[RegisteredCommand, ...] = ()
    cpus: float = 1
    memory_bytes: int = 1024 ** 3
    pids: int = 128
    tmpfs_bytes: int = 256 * 1024 ** 2
    command_timeout: float = 120
    worker_protocol: int = 1

    def __post_init__(self):
        identifier(self.id)
        if not isinstance(self.image_id, str) or not IMAGE_ID.fullmatch(self.image_id):
            raise ValueError('runtime profiles require an immutable image ID, never a tag')
        if type(self.cpus) not in (int, float) or not math.isfinite(self.cpus) or not 0 < self.cpus <= 4:
            raise ValueError('finite CPU bound required')
        for value, lower, upper in [(self.memory_bytes, 64 * 1024 ** 2, 4 * 1024 ** 3), (self.pids, 8, 512),
                                    (self.tmpfs_bytes, 1024 ** 2, 1024 ** 3)]:
            if type(value) is not int or not lower <= value <= upper:
                raise ValueError('finite execution resource bound required')
        if (type(self.command_timeout) not in (int, float) or not math.isfinite(self.command_timeout)
                or not 0 < self.command_timeout <= 600 or type(self.worker_protocol) is not int or self.worker_protocol != 1):
            raise ValueError('supported worker protocol and finite command timeout required')
        if (not isinstance(self.commands, (tuple, list)) or len(self.commands) > 32
                or any(not isinstance(command, RegisteredCommand) for command in self.commands)
                or len({command.id for command in self.commands}) != len(self.commands)):
            raise ValueError('unique bounded registered command definitions required')
        object.__setattr__(self, 'commands', tuple(self.commands))

    @property
    def json(self):
        return canonical_json(asdict(self))

    @property
    def sha256(self):
        return hashlib.sha256(self.json.encode()).hexdigest()

    def resolve(self, command_id):
        identifier(command_id)
        for command in self.commands:
            if command.id == command_id:
                return command.argv
        raise ExecutionUnavailable('command_id_not_registered')

    def inspect_image(self, cli):
        result = doctor(cli=cli, image_id=self.image_id)
        if not result.available:
            raise ExecutionUnavailable(result.reason)
        image = cli.json(['image', 'inspect', self.image_id])[0]
        config = image.get('Config', {})
        labels = config.get('Labels') or {}
        if (labels.get('io.mendtrace.worker-protocol') != str(self.worker_protocol)
                or labels.get('io.mendtrace.project') != 'MendTrace' or config.get('User') != '1000:1000'
                or config.get('Entrypoint') != ['python', '-I', '-m', 'mendtrace.execution.worker']):
            raise ExecutionUnavailable('trusted_worker_image_contract_mismatch')
        return {'image_id': self.image_id, 'profile_hash': self.sha256, 'worker_protocol': self.worker_protocol}


def bind_profile(store, task_id, profile, *, kind='execution'):
    if kind not in {'execution', 'verification'} or not isinstance(profile, ExecutionProfile):
        raise ValueError('trusted execution profile and binding kind required')
    spec = store.spec(task_id)
    expected = spec.execution_profile_id if kind == 'execution' else spec.verification_profile_id
    if profile.id != expected:
        raise ExecutionUnavailable('frozen_task_profile_id_mismatch')
    if canonical_json(store.events.redactor.sanitize(asdict(profile))) != profile.json:
        raise ExecutionUnavailable('profile_contains_sensitive_values')
    with store.database.transaction() as connection:
        previous = connection.execute('SELECT sha256,profile_json FROM task_profiles WHERE task_id=? AND kind=?', (task_id, kind)).fetchone()
        if previous:
            if previous['sha256'] != profile.sha256 or previous['profile_json'] != profile.json:
                raise ExecutionUnavailable('bound_profile_content_changed')
            return
        connection.execute('INSERT INTO task_profiles VALUES (?,?,?,?,?,?)',
                           (task_id, kind, profile.id, profile.json, profile.sha256, time.time()))
        store.events.emit(Event(task_id, 'profile.bound', {'kind': kind, 'profile_id': profile.id, 'sha256': profile.sha256}), connection=connection)


def profile_from_dict(definition):
    values = dict(definition)
    values['commands'] = tuple(RegisteredCommand(**command) for command in values.get('commands', []))
    return ExecutionProfile(**values)


def load_execution_profiles(path, *, kind='execution'):
    """Reuse the existing two-key trusted catalog, permitting ID→definition maps."""
    if kind not in {'execution', 'verification'}:
        raise ValueError('known profile catalog kind required')
    from ..tasks.spec import _document_bytes, _unique_object
    try:
        data = json.loads(_document_bytes(path), object_pairs_hook=_unique_object)
        if set(data) != {'execution', 'verification'} or not isinstance(data[kind], dict):
            raise ValueError
        result = {}
        for name, definition in data[kind].items():
            if not isinstance(definition, dict) or definition.get('id') != name:
                raise ValueError
            result[name] = profile_from_dict(definition)
        if not result or len(result) > 32:
            raise ValueError
        return result
    except (ValueError, TypeError, KeyError):
        raise ValueError('invalid explicit trusted execution profile catalog') from None
