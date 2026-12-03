"""One serialized boundary for controlled tool calls; legacy chat remains separate."""
import json
import threading
from dataclasses import dataclass, replace

from ..evidence.events import Event
from ..execution.commands import BackendTool
from ..policy.approvals import ApprovalService
from ..policy.engine import PolicyEngine, ToolBinding
from ..policy.files import GuardedFileTool
from ..policy.hooks import TrustedHooks
from ..policy.paths import PathMapper, PolicyDenied
from ..repository.git import TreeEntry, check_layout
from ..repository.patch import candidate_files
from ..repository.workspace import verify_handle
from ..tasks.lifecycle import StateConflict
from ..tools.base import FILE_MUTATION_LOCK
from .contracts import ToolErrorCode, ToolResult, ToolStatus
from .validation import ArgumentsError, SchemaRegistry

NATIVE = {'read_file', 'write_file', 'edit_file', 'glob', 'grep', 'todo_write', 'run_command', 'index_symbols'}


@dataclass(frozen=True)
class DispatchContext:
    store: object
    handle: object
    lease: object


def native_bindings(tools):
    bindings = []
    for tool in tools:
        name = tool.name
        if name not in NATIVE:
            raise PolicyDenied('unregistered_native_capability')
        if name == 'index_symbols':
            from ..indexing.tools import IndexSymbolsTool
            if type(tool) is not IndexSymbolsTool:
                raise PolicyDenied('untrusted_index_implementation')
            bindings.append(ToolBinding(tool))
        elif name in {'read_file', 'write_file', 'edit_file'}:
            bindings.append(ToolBinding(tool, write=name != 'read_file', path_parameter='file_path'))
        elif name in {'glob', 'grep'}:
            bindings.append(ToolBinding(tool, path_parameter='path', directory=True, allow_file=name == 'grep'))
        elif name == 'run_command':
            bindings.append(ToolBinding(tool, write=True, external=True))
        else:
            bindings.append(ToolBinding(tool))
    return bindings


class ToolDispatcher:
    def __init__(self, context, bindings, *, policy=None, approvals=None, hooks=None, backend=None):
        if hooks is not None and not isinstance(hooks, TrustedHooks):
            raise TypeError('controlled hooks must be trusted declarative proposals')
        self.hooks = hooks
        self.hook_results = []
        self.context = context
        self.backend = backend
        if backend is not None and getattr(backend, 'kind', None) == 'verification':
            raise PolicyDenied('verification_backend_is_not_agent_callable')
        if backend is not None and (backend.store is not context.store or backend.handle != context.handle or backend.lease != context.lease):
            raise PolicyDenied('execution_backend_context_mismatch')
        self.policy = policy or PolicyEngine()
        self.approvals = approvals or ApprovalService(context.store.database, events=context.store.events)
        self.bindings = {}
        self.schemas = SchemaRegistry()
        self._calls = set()
        self._lock = threading.RLock()
        for binding in bindings:
            name = binding.tool.name
            if name in {'bash', 'agent'} or (name not in NATIVE and not binding.external):
                raise PolicyDenied('unsupported_controlled_capability')
            if name.startswith('mcp__') and not binding.external:
                raise PolicyDenied('extension_cannot_claim_native_read_access')
            if name in NATIVE:
                expected = native_bindings([binding.tool])[0]
                if (binding.write, binding.path_parameter, binding.directory, binding.allow_file, binding.external) != (
                        expected.write, expected.path_parameter, expected.directory, expected.allow_file, expected.external):
                    raise PolicyDenied('native_capability_metadata_mismatch')
            if name == 'index_symbols' and (binding.tool.service.store is not context.store or binding.tool.service.handle != context.handle):
                raise PolicyDenied('index_service_context_mismatch')
            if name == 'run_command' and backend is None:
                raise PolicyDenied('registered_command_backend_required')
            if backend is not None and name in {'read_file', 'write_file', 'edit_file', 'glob', 'grep', 'run_command'}:
                binding = replace(binding, tool=BackendTool(binding.tool, backend))
            elif name in {'write_file', 'edit_file'}:
                binding = replace(binding, tool=GuardedFileTool(binding.tool, context.handle))
            self.schemas.register(name, binding.tool.parameters, binding.tool.argument_signature)
            self.bindings[name] = binding
        self.tools = tuple(binding.tool for binding in self.bindings.values())

    def _facts(self):
        context = self.context
        spec, _ = verify_handle(context.handle)
        frozen = context.store.spec(context.lease.task_id)
        if spec.input_hash != frozen.input_hash or context.handle.task_id != context.lease.task_id:
            raise PolicyDenied('frozen_context_mismatch')
        context.store.validate_lease(context.lease)
        files = candidate_files(context.handle)
        check_layout([TreeEntry(name, '100644', '0' * 40, path.stat().st_size) for name, path in files.items()])
        return frozen, context.store.get(frozen.task_id), PathMapper(context.handle, frozen)

    def dispatch(self, call, *, plan_mode=False):
        with self._lock:
            return self._dispatch(call, plan_mode=plan_mode)

    def _dispatch(self, call, *, plan_mode, _hook_depth=0):
        context = self.context
        identifier = call.id
        name = call.name if isinstance(call.name, str) and call.name else 'invalid_tool'

        def rejected(reason, *, code=ToolErrorCode.POLICY_DENIED, status=ToolStatus.DENIED):
            context.store.events.emit(Event(context.lease.task_id, 'policy.denied',
                                             {'reason_code': reason, 'tool_name': name, 'status': status.value},
                                             tool_call_id=identifier if isinstance(identifier, str) else None))
            return ToolResult(identifier if isinstance(identifier, str) and identifier.strip() else 'invalid_call', name, task_id=context.lease.task_id,
                              status=status, error_code=code, summary=reason)

        if not isinstance(identifier, str) or not identifier.strip() or identifier in self._calls:
            return rejected('duplicate_or_invalid_call', code=ToolErrorCode.INVALID_ARGUMENTS)
        self._calls.add(identifier)
        if name not in self.bindings:
            return rejected('unknown_controlled_tool', code=ToolErrorCode.UNKNOWN_TOOL)
        if getattr(call, 'parse_error', None):
            return rejected('invalid_arguments', code=ToolErrorCode.INVALID_ARGUMENTS, status=ToolStatus.ERROR)
        try:
            arguments = self.schemas.validate(name, call.arguments).arguments
        except ArgumentsError:
            return rejected('invalid_arguments', code=ToolErrorCode.INVALID_ARGUMENTS, status=ToolStatus.ERROR)
        binding = self.bindings[name]
        try:
            spec, task, mapper = self._facts()
            if name == 'run_command':
                self.backend.resolve_command(arguments['command_id'])
            if task['cancel_requested']:
                return rejected('cancellation_requested', code=ToolErrorCode.CANCELLED, status=ToolStatus.CANCELLED)
            decision = self.policy.evaluate(task, spec, binding, arguments, mapper, plan_mode=plan_mode)
            if decision.effect == 'ask' and not self.approvals.approved(spec.task_id, decision, self.policy.version):
                request = self.approvals.request(spec.task_id, decision, self.policy.version)
                context.store.transition(spec.task_id, task['row_version'], 'blocked', lease=context.lease, stop_reason='approval_required')
                return rejected('approval_required:' + request)
            action = context.store.begin_action(context.lease, identifier, decision.operation_hash)
        except PolicyDenied as error:
            return rejected(str(error))
        except StateConflict:
            return rejected('task_state_conflict')
        except ValueError:
            return rejected('invalid_resource')
        # The intent is committed before external execution. Unknown results are never replayed.
        identity = {'tool_call_id': identifier, 'task_id': spec.task_id, 'action_id': action}
        if self.backend is not None:
            identity['operation_hash'] = decision.operation_hash
            identity['operation_scope'] = decision.scope
        if binding.write and binding.path_parameter:
            approved = json.loads(decision.scope)
            identity['expected_sha256'] = approved['preconditions'][arguments[binding.path_parameter]]['sha256']
        try:
            with FILE_MUTATION_LOCK:
                current_spec, current_task, current_mapper = self._facts()
                current = self.policy.evaluate(current_task, current_spec, binding, arguments, current_mapper, plan_mode=plan_mode)
                if current.operation_hash != decision.operation_hash or not self.approvals.approved(spec.task_id, current, self.policy.version):
                    raise PolicyDenied('approved_operation_changed')
                execution = json.loads(json.dumps(arguments))
                if binding.path_parameter and self.backend is None:
                    parameter = binding.path_parameter
                    virtual = execution.get(parameter, '.' if binding.directory else None)
                    execution[parameter] = str(current_mapper.resolve(virtual, write=binding.write,
                                                                      directory=binding.directory, allow_file=binding.allow_file))
                result = binding.tool.execute_result(identity, **execution)
                if (not isinstance(result, ToolResult) or result.task_id != spec.task_id or result.action_id != action
                        or result.tool_call_id != identifier or result.tool_name != name):
                    raise ValueError('backend result identity mismatch')
                result.to_json()
        except PolicyDenied:
            result = ToolResult(identifier, name, task_id=spec.task_id, action_id=action, status=ToolStatus.DENIED,
                                error_code=ToolErrorCode.POLICY_DENIED, summary='execution_precondition_changed')
        except Exception:  # noqa: BLE001
            result = ToolResult(identifier, name, task_id=spec.task_id, action_id=action, status=ToolStatus.UNKNOWN,
                                error_code=ToolErrorCode.TOOL_EXCEPTION, summary='backend_failed_result_unconfirmed')
        result = context.store.finish_action(context.lease, action, result)
        if self.backend is not None and (result.status in {ToolStatus.UNKNOWN, ToolStatus.TIMEOUT, ToolStatus.CANCELLED}
                                        or result.error_code == ToolErrorCode.INTERNAL_ERROR):
            task = context.store.get(spec.task_id)
            if task['state'] == 'running':
                cancelled = bool(task['cancel_requested'])
                state = 'cancelled' if cancelled else 'blocked' if result.status == ToolStatus.UNKNOWN or result.error_code == ToolErrorCode.INTERNAL_ERROR else 'stopped'
                reason = 'cancellation_requested' if cancelled else 'backend_result_unconfirmed' if state == 'blocked' else 'execution_stopped'
                context.store.transition(spec.task_id, task['row_version'], state, lease=context.lease, stop_reason=reason)
        if self.hooks is not None and _hook_depth == 0 and result.status == ToolStatus.OK:
            for hook_name, proposal in self.hooks.proposals(name):
                context.store.events.emit(Event(spec.task_id, 'hook.proposed', {'hook_name': hook_name, 'tool_name': proposal.name},
                                                action_id=action, tool_call_id=proposal.id, parent_id=action))
                child = self._dispatch(proposal, plan_mode=plan_mode, _hook_depth=1)
                self.hook_results.append((action, hook_name, child))
        return result
