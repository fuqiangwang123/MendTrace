"""Shared budget entrance for reasoning and context summaries; offline by default."""
from dataclasses import replace

from ..context import estimate_tokens
from ..llm import LLMResponse
from ..runtime.budget import BudgetStop
from ..storage.database import StorageError
from ..tasks.spec import canonical_json
from .protocol import ModelCapabilities
from .single import ModelProtocolError


class AttemptAuditError(StorageError):
    def __init__(self, primary_error_type):
        self.primary_error_type = primary_error_type
        super().__init__('model request failed and audit persistence failed; intent retained')


def request_tokens(messages, tools=None):
    # Include full message fields, schemas and framing, using the existing estimator.
    return estimate_tokens([{'content': canonical_json({'messages': messages, 'tools': tools or []})}]) + 4 * len(messages) + 8 * len(tools or [])


class BudgetedModelClient:
    def __init__(self, manager, client, model, *, capabilities=None, allow_api=False):
        if type(allow_api) is not bool:
            raise ValueError('explicit API permission required')
        if getattr(client, 'network_enabled', True) is not False and not allow_api:
            raise BudgetStop('allow_api_required')
        if not isinstance(model, str) or not model or len(model) > 128:
            raise ValueError('explicit bounded model identifier required')
        self.manager, self.client, self.model = manager, client, model
        self.capabilities = capabilities or ModelCapabilities()

    def cancelled(self):
        task = self.manager.store.get(self.manager.task_id)
        return bool(task['cancel_requested']) or task['state'] != 'running'

    def chat(self, messages, tools=None, on_token=None, on_reasoning=None, *, purpose='reasoning'):
        estimated = request_tokens(messages, tools)
        if estimated + self.manager.limits.max_output_tokens > self.capabilities.context_window:
            raise BudgetStop('required_context_exceeds_window')
        if tools and not self.capabilities.tool_calling:
            raise BudgetStop('tool_calling_unavailable')
        if purpose == 'reasoning':
            self.manager.begin_round()
        reservation = self.manager.reserve(self.model, estimated, purpose=purpose)
        try:
            timeout = self.manager.start(reservation)
        except BudgetStop:
            self.manager.release(reservation)
            raise
        try:
            response = self.client.chat_once(messages=messages, tools=tools, model=self.model,
                                             max_output_tokens=self.manager.limits.max_output_tokens, timeout=timeout,
                                             on_token=on_token, on_reasoning=on_reasoning, cancelled=self.cancelled)
            if not isinstance(response, LLMResponse):
                raise ModelProtocolError('invalid_model_response')
        except BaseException as error:
            cancelled = isinstance(error, KeyboardInterrupt) or (isinstance(error, ModelProtocolError) and str(error) == 'cancelled')
            try:
                self.manager.record(reservation, state='cancelled' if cancelled else 'failed',
                                    error='cancelled' if cancelled else 'request_failed')
            except StorageError:
                raise AttemptAuditError(type(error).__name__) from None
            raise
        self.manager.record(reservation, usage_known=response.usage_known, prompt_tokens=response.prompt_tokens,
                            completion_tokens=response.completion_tokens)
        return replace(response, reasoning_content=None)

    def summary_client(self):
        return SummaryClient(self)


class SummaryClient:
    def __init__(self, parent):
        self.parent = parent

    def chat(self, messages, tools=None, on_token=None, on_reasoning=None):
        return self.parent.chat(messages, tools, on_token, on_reasoning, purpose='summary')
