"""Shared budget entrance for reasoning and context summaries; offline by default."""
import random
import time
from dataclasses import replace

from ..context import estimate_tokens
from ..llm import LLMResponse
from ..runtime.budget import BudgetStop
from ..storage.database import StorageError
from ..tasks.spec import canonical_json
from .protocol import ModelCapabilities
from .retry import RetryPolicy, classify_error, retry_after
from .single import ModelProtocolError


class AttemptAuditError(StorageError):
    def __init__(self, primary_error_type):
        self.primary_error_type = primary_error_type
        super().__init__('model request failed and audit persistence failed; intent retained')


def request_tokens(messages, tools=None):
    # Include full message fields, schemas and framing, using the existing estimator.
    return estimate_tokens([{'content': canonical_json({'messages': messages, 'tools': tools or []})}]) + 4 * len(messages) + 8 * len(tools or [])


class BudgetedModelClient:
    def __init__(self, manager, client, model, *, capabilities=None, allow_api=False,
                 fallback_models=(), retry_policy=None, wait=time.sleep, random_value=random.random):
        if type(allow_api) is not bool:
            raise ValueError('explicit API permission required')
        if getattr(client, 'network_enabled', True) is not False and not allow_api:
            raise BudgetStop('allow_api_required')
        if not isinstance(model, str) or not model or len(model) > 128:
            raise ValueError('explicit bounded model identifier required')
        self.manager, self.client, self.model = manager, client, model
        self.capabilities = capabilities or ModelCapabilities()
        if not isinstance(self.capabilities, ModelCapabilities) or not isinstance(fallback_models, (tuple, list)):
            raise TypeError('explicit model capabilities and fallback list required')
        if len(fallback_models) > 4 or any(not isinstance(name, str) or not name or len(name) > 128 for name in fallback_models):
            raise ValueError('bounded explicit fallback model list required')
        self.models = tuple(dict.fromkeys([model, *fallback_models]))
        if len(self.models) > 5 or any(not isinstance(name, str) or not name or len(name) > 128 for name in self.models):
            raise ValueError('bounded explicit fallback model list required')
        self.retry_policy = retry_policy or RetryPolicy()
        if not isinstance(self.retry_policy, RetryPolicy):
            raise TypeError('validated retry policy required')
        self.wait, self.random_value = wait, random_value

    def cancelled(self):
        task = self.manager.store.get(self.manager.task_id)
        return bool(task['cancel_requested']) or task['state'] != 'running'

    def chat(self, messages, tools=None, on_token=None, on_reasoning=None, *, purpose='reasoning'):
        if purpose not in {'reasoning', 'summary'}:
            raise ValueError('public model request purpose must be reasoning or summary')
        estimated = request_tokens(messages, tools)
        if estimated + self.manager.limits.max_output_tokens > self.capabilities.context_window:
            raise BudgetStop('required_context_exceeds_window')
        if tools and not self.capabilities.tool_calling:
            raise BudgetStop('tool_calling_unavailable')
        if purpose == 'reasoning':
            self.manager.begin_round()
        model_index = 0
        same_model_attempts = 0
        previous = None
        for attempt in range(self.retry_policy.max_attempts):
            current_purpose = purpose if attempt == 0 else 'retry' if same_model_attempts else 'fallback'
            reservation = self.manager.reserve(self.models[model_index], estimated, purpose=current_purpose,
                                                parent_id=previous, request_purpose=purpose)
            same_model_attempts += 1
            try:
                return self._attempt(reservation, messages, tools, on_token, on_reasoning)
            except Exception as error:
                if isinstance(error, (StorageError, BudgetStop)):
                    raise
                code, transient = classify_error(error)
                if code in {'authentication', 'invalid_request'}:
                    self.manager.stop(code)
                if not transient or attempt + 1 >= self.retry_policy.max_attempts:
                    raise
                if same_model_attempts > self.retry_policy.retries_per_model:
                    if model_index + 1 >= len(self.models):
                        raise
                    model_index += 1
                    same_model_attempts = 0
                delay = retry_after(error, now=self.manager.clock)
                if delay is not None and delay > self.retry_policy.max_delay:
                    raise BudgetStop('retry_after_exceeds_wait_limit') from None
                delay = delay if delay is not None else min(self.retry_policy.max_delay, self.retry_policy.initial_delay * 2 ** attempt)
                delay = min(self.retry_policy.max_delay, delay * (1 + self.retry_policy.jitter * self.random_value()))
                if delay >= self.manager.remaining_time():
                    raise BudgetStop('retry_delay_exceeds_task_deadline') from None
                while delay > 0:
                    if self.cancelled():
                        raise BudgetStop('cancellation_requested') from None
                    self.manager.remaining_time()
                    interval = min(delay, 0.25)
                    self.wait(interval)
                    delay -= interval
                previous = reservation.id
        raise BudgetStop('model_attempt_limit')

    def _attempt(self, reservation, messages, tools, on_token, on_reasoning):
        try:
            timeout = self.manager.start(reservation)
        except BudgetStop:
            self.manager.release(reservation)
            raise
        try:
            response = self.client.chat_once(messages=messages, tools=tools, model=reservation.model,
                                             max_output_tokens=self.manager.limits.max_output_tokens, timeout=timeout,
                                             on_token=on_token, on_reasoning=on_reasoning, cancelled=self.cancelled)
            if not isinstance(response, LLMResponse):
                raise ModelProtocolError('invalid_model_response')
        except BaseException as error:
            cancelled = isinstance(error, KeyboardInterrupt) or (isinstance(error, ModelProtocolError) and str(error) == 'cancelled')
            code, _ = classify_error(error)
            try:
                self.manager.record(reservation, state='cancelled' if cancelled else 'failed',
                                    error='cancelled' if cancelled else code)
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
