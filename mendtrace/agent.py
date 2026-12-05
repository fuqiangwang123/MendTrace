"""Core agent loop.

This is the heart of MendTrace.  The pattern is simple:

    user message -> LLM (with tools) -> tool calls? -> execute -> loop
                                      -> text reply? -> return to user

It keeps looping until the LLM responds with plain text (no tool calls),
which means it's done working and ready to report back.
"""

import concurrent.futures
import threading
import uuid
from collections.abc import Callable, Iterable
from typing import Generic, TypeVar

from .context import ContextManager
from .contextual.assembly import ContextAddition, ContextAssembler, ContextAssembly
from .contextual.facts import TaskFactsProvider
from .evidence.events import Event
from .models.client import BudgetedModelClient
from .models.protocol import ChatModel
from .permissions import Permission
from .prompt import PLAN_MODE_PROMPT, system_prompt
from .runtime.budget import BudgetStop
from .runtime.contracts import ToolErrorCode, ToolResult, ToolStatus
from .runtime.rendering import render_tool_result
from .runtime.validation import ArgumentsError, SchemaRegistry
from .tools import ALL_TOOLS
from .tools.agent import AgentTool
from .tools.base import Tool
from .tools.todo import TodoWriteTool

ChatModelType = TypeVar('ChatModelType', bound=ChatModel)


class Agent(Generic[ChatModelType]):
    def __init__(
        self,
        llm: ChatModelType,
        tools: list[Tool] | None = None,
        max_context_tokens: int = 128_000,
        max_rounds: int = 50,
        permission=None,
        hooks=None,
        task_store=None,
        task_id=None,
        dispatcher=None,
        on_checkpoint=None,
    ):
        self.dispatcher = dispatcher
        if on_checkpoint is not None and (dispatcher is None or not callable(on_checkpoint)):
            raise ValueError('checkpoint callbacks require a controlled dispatcher')
        self.on_checkpoint = on_checkpoint
        if dispatcher is not None:
            if hooks is not None:
                raise ValueError("controlled hooks must be registered through the dispatcher")
            if task_store is not None and task_store is not dispatcher.context.store:
                raise ValueError("controlled task store mismatch")
            if task_id is not None and task_id != dispatcher.context.lease.task_id:
                raise ValueError("controlled task identity mismatch")
            task_store, task_id = dispatcher.context.store, dispatcher.context.lease.task_id
            if tools is not None and tuple(tools) != dispatcher.tools:
                raise ValueError("controlled tools must match dispatcher registry")
            tools = list(dispatcher.tools)
        if (task_store is None) != (task_id is None):
            raise ValueError("task store and task ID must be supplied together")
        self.task_store = task_store
        self.task_id = task_id
        self.llm = llm
        self.tools = tools if tools is not None else ALL_TOOLS
        self.permission = permission
        self.hooks = hooks
        self._tool_by_name = {t.name: t for t in self.tools}
        self._schemas = SchemaRegistry()
        for tool in self.tools:
            self._schemas.register(tool.name, tool.parameters, tool.argument_signature)
        self.tool_results: dict[str, ToolResult] = {}
        self._claimed_calls: set[str] = set()
        self._results_lock = threading.Lock()
        self.messages: list[dict] = []
        self.context = ContextManager(max_tokens=max_context_tokens)
        self.max_rounds = max_rounds
        self._system = system_prompt(self.tools)
        self.plan_mode = False  # toggled by /plan; while on, mutating tools are refused
        self.context_assembler = None
        self.context_additions: list[ContextAddition] = []
        self.context_providers: list[Callable[[], Iterable[ContextAddition]]] = []
        self.last_context_assembly: ContextAssembly | None = None
        if isinstance(llm, BudgetedModelClient):
            if (dispatcher is None or llm.manager.store is not self.task_store or llm.manager.task_id != self.task_id):
                raise ValueError('budgeted task models require the matching controlled dispatcher')
            self.context_assembler = ContextAssembler(TaskFactsProvider(self.task_store), llm)

        # wire up sub-agent capability
        for t in self.tools:
            if isinstance(t, AgentTool):
                t._parent_agent = self

        self._todo = next((t for t in self.tools if isinstance(t, TodoWriteTool)), None)

    def _full_messages(self) -> list[dict]:
        system = self._system
        # re-injected every round, like the task list below, so a toggle made
        # between turns takes effect on the very next request
        if self.plan_mode:
            system += "\n\n" + PLAN_MODE_PROMPT
        # the task list is re-injected every round, so the model always sees the
        # current state rather than a stale copy buried in old tool results
        if self._todo is not None:
            rendered = self._todo.render()
            if rendered:
                system += "\n\n# Current task list\n" + rendered
        messages = [{"role": "system", "content": system}] + self.messages
        if self.context_assembler is not None:
            additions = list(self.context_additions)
            for provider in self.context_providers:
                additions.extend(provider())
            self.last_context_assembly = self.context_assembler.build(self.task_id, messages, additions,
                                                                      tools=self._tool_schemas())
            if additions:
                dropped = self.last_context_assembly.dropped_sources
                included = [item.source_id for item in sorted(additions, key=lambda item: item.priority, reverse=True)
                            if item.source_id not in dropped]
                self.task_store.events.emit(Event(self.task_id, 'context.assembled', {
                    'injected_sources': included, 'dropped_sources': list(dropped),
                    'estimated_tokens': self.last_context_assembly.estimated_tokens,
                    'scope': 'prepared_request_context; not evidence of a received model response',
                }))
            self.messages[:] = self.last_context_assembly.history_messages
            return self.last_context_assembly.messages
        return messages

    def _tool_schemas(self) -> list[dict]:
        return [t.schema() for t in self.tools]

    def chat(self, user_input: str, on_token=None, on_tool=None, on_reasoning=None) -> str:
        """Process one user message. May involve multiple LLM/tool rounds."""
        stop = self._task_stop_message()
        if stop is not None:
            return stop
        self.messages.append({"role": "user", "content": user_input})
        self._checkpoint()
        if self.context_assembler is None:
            self.context.maybe_compress(self.messages, self.llm)

        for _ in range(self.max_rounds):
            stop = self._task_stop_message()
            if stop is not None:
                return stop
            try:
                resp = self.llm.chat(
                    messages=self._full_messages(),
                    tools=self._tool_schemas(),
                    on_token=on_token,
                    on_reasoning=on_reasoning,
                )
            except BudgetStop as error:
                if self.context_assembler is None:
                    raise
                return self._stop_controlled(str(error))

            # no tool calls -> LLM is done, return text
            if not resp.tool_calls:
                self.messages.append(resp.message)
                self._checkpoint()
                return resp.content

            # tool calls -> execute (parallel when multiple, like Claude Code's
            # StreamingToolExecutor which runs independent tools concurrently)
            ids = [tc.id for tc in resp.tool_calls]
            historical = {message.get("tool_call_id") for message in self.messages if message.get("role") == "tool"}
            if (any(not isinstance(identifier, str) or not identifier.strip() for identifier in ids)
                    or len(set(ids)) != len(ids) or any(identifier in self._claimed_calls or identifier in historical for identifier in ids)
                    or any(not isinstance(tc.name, str) or not tc.name for tc in resp.tool_calls)):
                raise ValueError("invalid or reused tool call identities")
            self.messages.append(resp.message)

            try:
                if len(resp.tool_calls) == 1:
                    tc = resp.tool_calls[0]
                    if on_tool:
                        on_tool(tc.name, tc.arguments)
                    prepared = self._prepare_call(tc)
                    result = self._check_consent(tc) if prepared is None else None
                    if prepared is not None:
                        result = render_tool_result(prepared)
                    elif result is None:
                        result = self._exec_tool(tc, claimed=True)
                        self._post_hooks(tc, result)
                    else:
                        self._save_result(self._error_result(tc, ToolErrorCode.POLICY_DENIED, result, ToolStatus.DENIED))
                    self.messages.append({
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": result,
                    })
                else:
                    # parallel execution for multiple tool calls
                    results = self._exec_tools_parallel(resp.tool_calls, on_tool)
                    for tc, result in zip(resp.tool_calls, results):
                        self.messages.append({
                            "role": "tool",
                            "tool_call_id": tc.id,
                            "content": result,
                        })
            except KeyboardInterrupt:
                # Ctrl+C mid-execution would leave the assistant tool_calls
                # message without replies, poisoning the next request; backfill
                self._answer_pending_tool_calls(resp.tool_calls)
                raise

            # compress if tool outputs are big
            self._checkpoint()
            stop = self._task_stop_message()
            if stop is not None:
                return stop
            if self.context_assembler is None:
                self.context.maybe_compress(self.messages, self.llm)

        return self._stop_controlled('agent_round_limit') if self.context_assembler is not None else "(reached maximum tool-call rounds)"

    def _checkpoint(self):
        if self.on_checkpoint is not None:
            self.on_checkpoint(self)

    def _stop_controlled(self, reason):
        task = self.task_store.get(self.task_id)
        cancelled = bool(task['cancel_requested'])
        reason = 'cancellation_requested' if cancelled else reason
        if task['state'] == 'running':
            self.task_store.transition(self.task_id, task['row_version'], 'cancelled' if cancelled else 'stopped',
                                       lease=self.dispatcher.context.lease, stop_reason=reason)
        return 'Task stopped: ' + reason + '.'

    def _task_cancelled(self):
        return self.task_store is not None and bool(self.task_store.get(self.task_id)['cancel_requested'])

    def _task_stop_message(self):
        if self.task_store is None:
            return None
        task = self.task_store.get(self.task_id)
        if task['cancel_requested']:
            return 'Task cancellation requested.'
        if task['state'] != 'running':
            return 'Task is not executable; inspect its persisted state before continuing.'
        return None

    def _pre_hooks(self, tc) -> str | None:
        """PreToolUse hooks, fired before consent. A string return blocks the
        call and becomes the tool result the model sees; None lets it through."""
        if self.hooks is None:
            return None
        return self.hooks.run_pre(tc.name, tc.arguments)

    def _post_hooks(self, tc, result: str):
        """PostToolUse hooks observe a finished call; they can never block."""
        if self.hooks is not None:
            self.hooks.run_post(tc.name, tc.arguments, result)

    def _check_consent(self, tc):
        if self.dispatcher is not None:
            return None  # Controlled policy owns consent; never invoke legacy hooks/Permission twice.
        if self._task_cancelled():
            return "Task cancellation requested."
        blocked = self._pre_hooks(tc)
        return blocked if blocked is not None else self._permit(tc)

    def _permit(self, tc) -> str | None:
        """Consent check for one call. None means go ahead; a string is the
        refusal, returned as the tool result instead of executing."""
        # plan mode outranks consent, even --yes: while it's on nothing mutates
        if self.plan_mode and tc.name not in Permission.READ_ONLY:
            return (
                "Plan mode is on, so this call was refused: plan mode is "
                "read-only. Do not retry it. Keep investigating with the "
                "read-only tools, then present the plan and stop. The user can "
                'approve it by typing "approve", or exit plan mode with /plan.'
            )
        if self.permission is None:
            return None
        return self.permission.check(tc.name, tc.arguments)

    def _error_result(self, tc, code, summary, status=ToolStatus.ERROR):
        name = getattr(tc, "name", None)
        name = name if isinstance(name, str) and name else "invalid_tool"
        return ToolResult(tool_call_id=str(tc.id) or uuid.uuid4().hex, tool_name=name,
                          status=status, error_code=code, summary=summary)

    def _save_result(self, result):
        with self._results_lock:
            self.tool_results[result.tool_call_id] = result
        return result

    def _prepare_call(self, tc):
        error = None
        with self._results_lock:
            if not isinstance(tc.id, str) or not tc.id.strip() or tc.id in self._claimed_calls:
                error = self._error_result(tc, ToolErrorCode.INVALID_ARGUMENTS, "Error: duplicate or invalid tool call ID")
            else:
                self._claimed_calls.add(tc.id)
        if error is not None:
            return error  # Preserve any earlier real result for this ID.
        if self.dispatcher is not None:
            return None  # Schema, capabilities, paths and approval have one controlled boundary.
        if not isinstance(tc.name, str) or not tc.name:
            return self._save_result(self._error_result(tc, ToolErrorCode.INVALID_ARGUMENTS, "Error: invalid tool name"))
        if tc.name not in self._tool_by_name:
            return self._save_result(self._error_result(tc, ToolErrorCode.UNKNOWN_TOOL, f"Error: unknown tool '{tc.name}'"))
        if getattr(tc, "parse_error", None):
            return self._save_result(self._error_result(tc, ToolErrorCode.INVALID_ARGUMENTS,
                                                       f"Error: bad arguments for {tc.name}: malformed JSON"))
        try:
            self._schemas.validate(tc.name, tc.arguments)
        except ArgumentsError:
            return self._save_result(self._error_result(tc, ToolErrorCode.INVALID_ARGUMENTS,
                                                       f"Error: bad arguments for {tc.name}"))
        return None

    def _exec_tool_result(self, tc, *, claimed=False):
        if not claimed:
            error = self._prepare_call(tc)
            if error is not None:
                return error
        if self.dispatcher is not None:
            return self._save_result(self.dispatcher.dispatch(tc, plan_mode=self.plan_mode))
        if self._task_cancelled():
            return self._save_result(self._error_result(tc, ToolErrorCode.CANCELLED,
                                                       "Task cancellation requested.", ToolStatus.CANCELLED))
        try:
            arguments = self._schemas.validate(tc.name, tc.arguments).arguments
            result = self._tool_by_name[tc.name].execute_result({"tool_call_id": tc.id}, **arguments)
            if not isinstance(result, ToolResult) or result.tool_call_id != tc.id or result.tool_name != tc.name:
                raise ValueError("tool returned a mismatched result")
            result.to_json()  # Reject nonserializable overrides at the same execution boundary.
        except ArgumentsError:
            result = self._error_result(tc, ToolErrorCode.INVALID_ARGUMENTS, f"Error: bad arguments for {tc.name}")
        except Exception as error:  # noqa: BLE001
            from .mcp import MCPError
            reason = "server exited" if isinstance(error, MCPError) and getattr(error, "code", None) == "server_exited" else "tool failed"
            result = self._error_result(tc, ToolErrorCode.TOOL_EXCEPTION, f"Error executing {tc.name}: {reason}")
        return self._save_result(result)

    def _exec_tool(self, tc, *, claimed=False) -> str:
        return render_tool_result(self._exec_tool_result(tc, claimed=claimed))

    def _exec_tools_parallel(self, tool_calls, on_tool=None) -> list[str]:
        """Run multiple tool calls concurrently using threads.

        This is inspired by Claude Code's StreamingToolExecutor which starts
        executing tools while the model is still generating.  We simplify to:
        when the model returns N tool calls at once, run them in parallel.
        """
        if self.dispatcher is not None:
            outputs = []
            for call in tool_calls:
                if on_tool:
                    on_tool(call.name, call.arguments)
                outputs.append(self._exec_tool(call))
            return outputs
        from .tools.bash import get_tracked_cwd, set_tracked_cwd

        for tc in tool_calls:
            if on_tool:
                on_tool(tc.name, tc.arguments)

        # hooks and consent are settled up front on this thread: prompting
        # from pool workers would interleave several prompts on one terminal
        results = []
        for tc in tool_calls:
            prepared = self._prepare_call(tc)
            blocked = self._check_consent(tc) if prepared is None else None
            if blocked is not None:
                self._save_result(self._error_result(tc, ToolErrorCode.POLICY_DENIED, blocked, ToolStatus.DENIED))
            results.append(render_tool_result(prepared) if prepared is not None else blocked)
        # the tracked cwd is thread-local, so pool workers would otherwise
        # start from the launch directory: hand the session cwd in, and merge
        # any cd back in call order so the batch behaves like a sequence
        session_cwd = get_tracked_cwd()
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            def run(i, tc, base_cwd):
                is_bash = tc.name == "bash"
                if is_bash and base_cwd is not None:
                    set_tracked_cwd(base_cwd)
                out = self._exec_tool(tc, claimed=True)
                if not is_bash:
                    return i, out, None
                cwd_after = get_tracked_cwd()
                # only a worker that actually moved the dir reports back; a
                # sibling that merely inherited the base must not revert a cd
                return i, out, cwd_after if cwd_after != base_cwd else None

            futures = {
                i: pool.submit(run, i, tc, session_cwd)
                for i, tc in enumerate(tool_calls)
                if results[i] is None
            }
            for i, future in futures.items():
                i, results[i], worker_cwd = future.result()
                if worker_cwd is not None:
                    session_cwd = worker_cwd
                    set_tracked_cwd(worker_cwd)
        for i in futures:
            output = results[i]
            assert isinstance(output, str)
            self._post_hooks(tool_calls[i], output)
        assert all(isinstance(result, str) for result in results)
        return [str(result) for result in results]

    def _answer_pending_tool_calls(self, tool_calls):
        """Backfill a tool reply for every call that didn't get one.

        OpenAI-compatible APIs reject a request where an assistant message has
        tool_calls without a matching tool reply for each id, so this keeps the
        history valid when execution is interrupted partway through.
        """
        answered = {m.get("tool_call_id") for m in self.messages if m.get("role") == "tool"}
        for tc in tool_calls:
            if tc.id not in answered:
                if tc.id not in self.tool_results:
                    self._save_result(self._error_result(tc, ToolErrorCode.CANCELLED, "[interrupted]", ToolStatus.UNKNOWN))
                self.messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": "[interrupted]",
                })

    def reset(self):
        """Clear conversation history."""
        self.messages.clear()
        self.tool_results.clear()
        self._claimed_calls.clear()
        # a user-visible reset must not leak the dead conversation's checklist
        # into the next system prompt
        todo = self._tool_by_name.get("todo_write")
        if isinstance(todo, TodoWriteTool):
            todo._tasks = []
