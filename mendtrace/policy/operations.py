"""Immutable operation facts; normalization never authorizes or executes a tool."""
import json
from dataclasses import dataclass

from ..tasks.spec import canonical_json, digest, identifier
from .paths import check_glob


@dataclass(frozen=True)
class Operation:
    """A canonical, detached snapshot produced by normalize_operation."""

    scope: str

    def __post_init__(self):
        try:
            value = json.loads(self.scope)
            required = {'task_id', 'input_version', 'input_hash', 'tool', 'args_hash', 'paths',
                        'preconditions', 'policy_version', 'capabilities', 'command_id'}
            if not isinstance(value, dict) or set(value) != required or canonical_json(value) != self.scope:
                raise ValueError
        except (TypeError, ValueError):
            raise ValueError('invalid canonical operation snapshot') from None

    @property
    def operation_hash(self) -> str:
        return digest(self.scope.encode('utf-8'))

    def to_dict(self) -> dict:
        return json.loads(self.scope)


def normalize_operation(*, spec, input_version: int, binding, arguments: dict, mapper,
                        policy_version: str, command_id: str | None = None) -> Operation:
    """Reuse task/path validation and bind execution facts without retaining mutable inputs."""
    if type(input_version) is not int or input_version < 1:
        raise ValueError('input version must be a positive integer')
    if not isinstance(policy_version, str) or not policy_version.strip():
        raise ValueError('policy version required')
    if not isinstance(arguments, dict) or any(not isinstance(key, str) for key in arguments):
        raise ValueError('operation arguments must be a JSON object')
    capabilities = {name: getattr(binding, name) for name in ('write', 'external', 'directory', 'allow_file')}
    if any(type(value) is not bool for value in capabilities.values()):
        raise ValueError('registered capabilities must be boolean')
    tool_name = identifier(binding.tool.name)
    if command_id is not None:
        identifier(command_id)  # A reference only; actual command registration is enforced by the dispatcher.
    try:
        serialized = canonical_json(arguments)
        copied = json.loads(serialized)
    except (ValueError, TypeError, OverflowError):
        raise ValueError('operation arguments must be finite JSON') from None
    paths, preconditions = {}, {}
    if command_id is not None:
        preconditions['.'] = mapper.tree_precondition()
    if binding.path_parameter:
        parameter = identifier(binding.path_parameter)
        name = copied.get(parameter, '.' if binding.directory else None)
        mapper.resolve(name, write=binding.write, directory=binding.directory, allow_file=binding.allow_file)
        paths[parameter] = name
        if binding.write:
            preconditions[name] = mapper.precondition(name)
    if tool_name == 'glob':
        check_glob(copied.get('pattern'))
    if tool_name == 'grep' and copied.get('include') is not None:
        check_glob(copied['include'])
    return Operation(canonical_json({
        'task_id': spec.task_id, 'input_version': input_version, 'input_hash': spec.input_hash,
        'tool': tool_name, 'args_hash': digest(serialized.encode('utf-8')),
        'paths': paths, 'preconditions': preconditions, 'policy_version': policy_version,
        'capabilities': capabilities, 'command_id': command_id,
    }))
