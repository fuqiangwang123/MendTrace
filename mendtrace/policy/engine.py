"""Deny-first policy decisions over immutable operation snapshots."""
from dataclasses import dataclass

from .operations import normalize_operation
from .paths import PolicyDenied


@dataclass(frozen=True)
class ToolBinding:
    tool: object
    write: bool = False
    path_parameter: str | None = None
    directory: bool = False
    allow_file: bool = False
    external: bool = False


@dataclass(frozen=True)
class PolicyDecision:
    effect: str
    reason_code: str
    operation_hash: str
    scope: str


class PolicyEngine:
    def __init__(self, version='1'):
        if not isinstance(version, str) or not version:
            raise ValueError('policy version required')
        self.version = version

    def evaluate(self, task, spec, binding, arguments, mapper, *, plan_mode=False):
        if task['state'] != 'running' or task['cancel_requested']:
            raise PolicyDenied('task_not_executable')
        if plan_mode and (binding.write or binding.external):
            raise PolicyDenied('plan_read_only')
        operation = normalize_operation(spec=spec, input_version=task['current_version'], binding=binding,
                                        arguments=arguments, mapper=mapper, policy_version=self.version,
                                        command_id=arguments.get('command_id') if binding.tool.name == 'run_command' else None)
        return PolicyDecision('ask' if binding.write or binding.external else 'allow',
                              'approval_required' if binding.write or binding.external else 'read_allowed',
                              operation.operation_hash, operation.scope)
