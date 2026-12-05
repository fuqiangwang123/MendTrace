"""Business feedback around the original Agent, never a second inference loop."""
import json
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

from .. import session
from ..agent import Agent
from ..contextual.assembly import paired_blocks
from ..evidence.artifacts import checked_path
from ..evidence.events import Event
from ..execution.docker import DockerBackend
from ..models.client import BudgetedModelClient
from ..policy.paths import PathMapper
from ..repository.git import git
from ..repository.patch import build_patch
from ..repository.workspace import verify_handle
from ..runtime.budget import BudgetStop
from ..runtime.dispatcher import DispatchContext, ToolDispatcher, native_bindings
from ..tools.edit import EditFileTool
from ..tools.glob_tool import GlobTool
from ..tools.grep import GrepTool
from ..tools.read import ReadFileTool
from ..tools.write import WriteFileTool
from ..verification.verifier import Verifier
from .lifecycle import TERMINAL, StateConflict
from .recovery import RecoveryService, inspect_session_checkpoint
from .spec import canonical_json, digest


@dataclass(frozen=True)
class ScopedWriteApproval:
    tool_name: str
    arguments: dict
    expected_before_sha256: str | None

    def __post_init__(self):
        if self.tool_name not in {'write_file', 'edit_file'} or not isinstance(self.arguments, dict):
            raise ValueError('explicit native write intent required')
        if len(canonical_json(self.arguments).encode()) > 1024 * 1024:
            raise ValueError('write approval exceeds byte limit')
        object.__setattr__(self, 'arguments', MappingProxyType(json.loads(canonical_json(self.arguments))))


class TaskController:
    def __init__(self, store, handle, model, execution_profile, verification_profile, *, cli=None, lease=None,
                 max_candidates=3, approval_plan=(), context_additions=(), index_tools=False, repo_map_tokens=0, memory_refs=()):
        spec, _ = verify_handle(handle)
        if (not isinstance(model, BudgetedModelClient) or model.manager.store is not store or model.manager.task_id != spec.task_id
                or store.spec(spec.task_id).input_hash != spec.input_hash or execution_profile.id != spec.execution_profile_id
                or verification_profile.id != spec.verification_profile_id
                or execution_profile.image_id != verification_profile.execution.image_id):
            raise StateConflict('controlled task/model/profiles must match the frozen input and image')
        if type(max_candidates) is not int or not 1 <= max_candidates <= 10:
            raise ValueError('bounded candidate attempts required')
        if (not isinstance(approval_plan, (tuple, list)) or len(approval_plan) > max_candidates
                or any(not isinstance(batch, (tuple, list)) or len(batch) > 32
                       or any(not isinstance(intent, ScopedWriteApproval) for intent in batch) for batch in approval_plan)):
            raise ValueError('explicit bounded scoped approval plan required')
        if type(index_tools) is not bool:
            raise ValueError('explicit index tool enablement required')
        self.index_tools = index_tools
        if type(repo_map_tokens) is not int or not 0 <= repo_map_tokens <= 8192:
            raise ValueError('explicit bounded RepoMap allocation required')
        self.repo_map_tokens = repo_map_tokens
        self.store, self.handle, self.model, self.spec = store, handle, model, spec
        self.execution_profile, self.verification_profile, self.cli = execution_profile, verification_profile, cli
        self.lease, self.max_candidates, self.approval_plan = lease, max_candidates, tuple(tuple(batch) for batch in approval_plan)
        self.additions = tuple(context_additions)
        from ..memory.context import MemoryContextProvider
        self.memory_provider = MemoryContextProvider(store,spec,memory_refs)
        self.agent = self.backend = self.verifier = None
        self.failure_type = None
        self.run_id, self.session_id = uuid.uuid4().hex, 'task-' + digest(spec.task_id.encode())[:12] + '-' + uuid.uuid4().hex
        source = Path(git(handle.cache, 'config', '--get', 'remote.origin.url').decode('utf-8').strip()).absolute()
        if session.SESSIONS_DIR.absolute().is_relative_to(handle.root) or session.SESSIONS_DIR.absolute().is_relative_to(source):
            raise StateConflict('conversation state must remain outside target task and source')
        if store.events.redactor.text(model.model) != model.model:
            raise StateConflict('sensitive model identifier cannot be recorded')
        with store.database.transaction() as connection:
            started = connection.execute('SELECT started_at FROM budget_usage WHERE task_id=?', (spec.task_id,)).fetchone()[0]
        self.deadline = started + model.manager.limits.task_timeout

    def _enter(self):
        task = self.store.get(self.spec.task_id)
        if self.lease is None:
            with self.store.database.transaction() as connection:
                owner = connection.execute('SELECT owner FROM execution_leases WHERE task_id=?', (self.spec.task_id,)).fetchone()
            if owner and owner['owner']:
                raise StateConflict('existing owner requires explicit recovery; never steal execution')
        if task['state'] == 'created':
            self.store.transition(self.spec.task_id, task['row_version'], 'preparing')
            task = self.store.get(self.spec.task_id)
        if task['state'] == 'preparing':
            self.store.transition(self.spec.task_id, task['row_version'], 'ready')
            task = self.store.get(self.spec.task_id)
        if task['state'] not in {'ready', 'running'}:
            raise StateConflict('task requires recovery before normal execution')
        if self.lease is None:
            self.lease = self.store.acquire_lease(self.spec.task_id, 'controller-' + self.run_id[:16], ttl=300)
        self.store.validate_lease(self.lease)
        if task['state'] == 'ready':
            self.store.transition(self.spec.task_id, task['row_version'], 'running', lease=self.lease)

    def _checkpoint(self, agent):
        self.store.heartbeat(self.lease, ttl=300)
        paired_blocks(agent.messages)
        messages = self.store.events.redactor.sanitize(agent.messages)
        checked_path(session.SESSIONS_DIR.absolute())
        checked_path(session.SESSIONS_DIR.absolute() / (self.session_id + '.json'))
        actual = session.save_session(messages, self.model.model, self.session_id)
        if actual != self.session_id:
            raise StateConflict('controlled session identity changed')
        with self.store.database.transaction() as connection:
            self.store._lease(connection, self.spec.task_id, self.lease)
            self.store.events.emit(Event(self.spec.task_id, 'checkpoint.created',
                                         {'messages_sha256': digest(canonical_json(messages).encode()), 'message_count': len(messages),
                                          'generation': self.lease.generation, 'model': self.model.model,
                                          'input_hash': self.spec.input_hash}, run_id=self.run_id, session_id=self.session_id), connection=connection)

    def _approve(self, index):
        assert self.agent is not None
        if index >= len(self.approval_plan):
            return
        mapper = PathMapper(self.handle, self.spec)
        for intent in self.approval_plan[index]:
            binding = self.agent.dispatcher.bindings[intent.tool_name]
            args = dict(intent.arguments)
            self.agent.dispatcher.schemas.validate(intent.tool_name, args)
            target = mapper.resolve(args['file_path'], write=True)
            actual = digest(target.read_bytes()) if target.is_file() else None
            if actual != intent.expected_before_sha256:
                raise StateConflict('explicit approval precondition changed')
            decision = self.agent.dispatcher.policy.evaluate(self.store.get(self.spec.task_id), self.spec, binding, args, mapper)
            request = self.agent.dispatcher.approvals.request(self.spec.task_id, decision, self.agent.dispatcher.policy.version)
            self.agent.dispatcher.approvals.decide(request, approve=True)

    def _stop(self, state, reason):
        task = self.store.get(self.spec.task_id)
        if task['state'] not in TERMINAL:
            self.store.transition(self.spec.task_id, task['row_version'], 'cancelled' if task['cancel_requested'] else state,
                                  lease=self.lease, stop_reason='cancellation_requested' if task['cancel_requested'] else reason)

    def _tools(self):
        tools = [ReadFileTool(), WriteFileTool(), EditFileTool(), GlobTool(), GrepTool()]
        if self.index_tools:
            from ..indexing.query import IndexService
            from ..indexing.tools import IndexSymbolsTool
            tools.append(IndexSymbolsTool(IndexService(self.store, self.handle)))
        return tools

    def run(self):
        task = self.store.get(self.spec.task_id)
        if task['state'] in TERMINAL:
            return {'task_id': self.spec.task_id, 'state': task['state'], 'execution_started': False, 'reason': 'already_terminal'}
        self._enter()
        started = time.monotonic()
        self.backend = DockerBackend(self.store, self.handle, self.lease, self.execution_profile, cli=self.cli, task_deadline=self.deadline)
        self.verifier = Verifier(self.store, self.handle, self.lease, self.verification_profile, cli=self.cli, task_deadline=self.deadline)
        try:
            self.model.manager.remaining_time()
            self.backend.start()
            dispatcher = ToolDispatcher(DispatchContext(self.store, self.handle, self.lease),
                                         native_bindings(self._tools()), backend=self.backend)
            self.agent = Agent(self.model, dispatcher=dispatcher, max_rounds=self.model.manager.limits.max_rounds,
                               max_context_tokens=self.model.capabilities.context_window, on_checkpoint=self._checkpoint)
            self.agent.context_additions = list(self.additions)
            if self.spec.memory_refs:
                self.agent.context_providers.append(self.memory_provider)
            if self.repo_map_tokens:
                from ..indexing.query import IndexService
                from ..indexing.repomap import RepoMapContextProvider
                self.agent.context_providers.append(RepoMapContextProvider(IndexService(self.store, self.handle), self.repo_map_tokens))
            self._checkpoint(self.agent)
            self.store.link_session(self.spec.task_id, self.session_id, lease=self.lease)
            with self.store.database.transaction() as connection:
                self.store._lease(connection, self.spec.task_id, self.lease)
                self.store.events.emit(Event(self.spec.task_id, 'run.started',
                                             {'mode': 'offline' if self.model.client.network_enabled is False else 'api',
                                              'generation': self.lease.generation}, run_id=self.run_id, session_id=self.session_id), connection=connection)
            baseline = self.verifier.run_baseline()
            if baseline['verdict'] == 'reproduced':
                self._repair()
        except KeyboardInterrupt:
            self.store.request_cancel(self.spec.task_id)
            self._stop('cancelled', 'cancellation_requested')
        except BudgetStop:
            self._stop('stopped', 'task_budget_exhausted')
        except Exception as error:  # noqa: BLE001
            self.failure_type = type(error).__name__[:80]
            self._stop('blocked', 'controlled_execution_or_checkpoint_failed')
        finally:
            self.backend.close()
            if self.verifier.last_backend is not None:
                self.verifier.last_backend.close()
            try:
                self.store.release_lease(self.lease)
            except StateConflict:
                pass  # An unresolved action retains its owner; recovery must inspect it.
        task = self.store.get(self.spec.task_id)
        self.store.events.emit(Event(self.spec.task_id, 'run.stopped', {'state': task['state'], 'reason': task['stop_reason']},
                                     run_id=self.run_id, session_id=self.session_id))
        return {'task_id': self.spec.task_id, 'state': task['state'], 'reason': task['stop_reason'],
                'execution_started': True, 'session_id': self.session_id, 'duration_ms': (time.monotonic() - started) * 1000,
                'safe_error_type': self.failure_type,
                'budget': self.model.manager.snapshot()}

    def _repair(self):
        assert self.agent is not None and self.verifier is not None
        failed = set()
        feedback = ('Diagnose and repair the untrusted issue below. Independent verification determines success.\n'
                    + self.store.events.redactor.text(self.spec.issue_snapshot))
        for index in range(self.max_candidates):
            self.model.manager.remaining_time()
            self._approve(index)
            self.agent.chat(feedback)
            if self.store.get(self.spec.task_id)['state'] != 'running':
                return
            patch = build_patch(self.handle)
            if not patch.changed_paths or patch.sha256 in failed:
                self._stop('failed', 'empty_or_repeated_candidate')
                return
            self.model.manager.remaining_time()
            result = self.verifier.verify_patch()
            if result['verdict'] != 'failed':
                return
            failed.add(patch.sha256)
            feedback = 'Independent verification rejected the candidate. Repair within the original scope.\n' + canonical_json(
                {'verification_id': result['id'], 'reason': result['reason'], 'outcomes': result['outcomes']})
        self._stop('failed', 'candidate_attempt_limit')

    def resume(self):
        """Read-only assessment; fenced takeover is integrated in F003.6."""
        from ..execution.doctor import DockerCLI
        from ..execution.inspection import DockerRecoveryInspector
        inspector = DockerRecoveryInspector(self.store, self.cli or DockerCLI())
        actual = inspector.observe(self.handle)
        result = RecoveryService(self.store, inspector).inspect(self.spec.task_id, self.handle)
        if actual.all_stopped and result['reason'] == 'existing_owner_requires_resource_inspection':
            result['reason'] = 'resource_stop_confirmed_reconciliation_pending'
        result['resources'] = {'all_stopped': actual.all_stopped, 'observations': list(actual.observations), 'reason': actual.reason}
        result['session'] = inspect_session_checkpoint(self.store, self.spec.task_id)
        return result
