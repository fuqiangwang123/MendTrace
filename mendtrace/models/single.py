"""Explicit single-attempt adapters, isolated from legacy chat retry/fallback loops."""
import sys
import threading
import time
from types import SimpleNamespace

from ..llm import LLM, LiteLLM


class ModelProtocolError(RuntimeError):
    """A safe protocol code, without provider payloads or private reasoning."""


class SingleAttemptModel:
    network_enabled = True

    def __init__(self, provider, *, output_parameter='max_tokens', thinking_mode=None):
        if type(provider) not in (LLM, LiteLLM):
            raise TypeError('a supported explicit provider is required')
        self.provider = provider
        if output_parameter not in {'max_tokens', 'max_completion_tokens'}:
            raise ValueError('explicit supported output token parameter required')
        self.output_parameter = output_parameter
        if thinking_mode not in (None, 'disabled'):
            raise ValueError('only explicit disabled thinking mode is supported')
        self.thinking_mode = thinking_mode

    def chat_once(self, *, messages, tools, model, max_output_tokens, timeout,
                  on_token=None, on_reasoning=None, cancelled=None):
        deadline = time.monotonic() + timeout
        if cancelled and cancelled():
            raise ModelProtocolError('cancelled')
        # Provider configuration is trusted, but must not reintroduce another retry
        # loop, override the selected model, or remove the finite output reservation.
        extra = {key: value for key, value in self.provider.extra.items() if key in {'temperature', 'top_p', 'seed'}}
        params = dict(extra, model=model, messages=messages, stream=True,
                      stream_options={'include_usage': True})
        params[self.output_parameter] = max_output_tokens
        if self.thinking_mode == 'disabled':
            params['extra_body'] = {'thinking': {'type': 'disabled'}}
        if tools:
            params['tools'] = tools
        if isinstance(self.provider, LiteLLM):
            from importlib import import_module
            litellm = import_module("litellm")
            params.update(num_retries=0, max_retries=0, timeout=timeout, fallbacks=[],
                          context_window_fallbacks=[], content_policy_fallbacks=[], disable_fallbacks=True,
                          enable_mid_stream_fallback_continuation=False, drop_params=False)
            if self.provider.api_key:
                params['api_key'] = self.provider.api_key
            if self.provider.base_url:
                params['api_base'] = self.provider.base_url
            stream = litellm.completion(**params)
        else:
            stream = self.provider.client.with_options(max_retries=0, timeout=timeout).chat.completions.create(**params)
        expired = threading.Event()
        close_lock = threading.Lock()
        closed = False

        def close_stream():
            nonlocal closed
            with close_lock:
                if not closed:
                    close = getattr(stream, 'close', None)
                    if close is not None:
                        close()
                    closed = True

        def on_deadline():
            expired.set()
            try:
                close_stream()
            except Exception:  # noqa: BLE001, S110
                pass  # The owning thread checks closure and reports the finite deadline.

        timer = threading.Timer(max(0, deadline - time.monotonic()), on_deadline)
        timer.daemon = True
        timer.start()
        finished = False
        total_bytes = 0
        identities: dict[int, dict[str, str]] = {}

        def chunks():
            nonlocal finished, total_bytes
            for chunk in stream:
                if expired.is_set() or time.monotonic() >= deadline:
                    raise ModelProtocolError('request_deadline')
                if cancelled and cancelled():
                    raise ModelProtocolError('cancelled')
                usage = getattr(chunk, 'usage', None)
                if usage is not None:
                    counts = [getattr(usage, name, None) for name in ('prompt_tokens', 'completion_tokens')]
                    if not all(type(value) is int and 0 <= value < 2 ** 63 for value in counts):
                        usage = SimpleNamespace(prompt_tokens=None, completion_tokens=None)
                choices = getattr(chunk, 'choices', None) or []
                if len(choices) > 1:
                    raise ModelProtocolError('multiple_choices_not_supported')
                clean = []
                for choice in choices:
                    finish = getattr(choice, 'finish_reason', None)
                    if finish is not None:
                        if finish not in {'stop', 'tool_calls'}:
                            raise ModelProtocolError('incomplete_model_response')
                        finished = True
                    delta = getattr(choice, 'delta', None)
                    content = getattr(delta, 'content', None)
                    reasoning = getattr(delta, 'reasoning_content', None) or getattr(delta, 'reasoning', None)
                    calls = getattr(delta, 'tool_calls', None) or []
                    if len(calls) > 128:
                        raise ModelProtocolError('tool_call_limit')
                    texts = [content, reasoning]
                    for call in calls:
                        index = getattr(call, 'index', None)
                        name = getattr(getattr(call, 'function', None), 'name', None)
                        arguments = getattr(getattr(call, 'function', None), 'arguments', None)
                        call_id = getattr(call, 'id', None)
                        if type(index) is not int or not 0 <= index < 128:
                            raise ModelProtocolError('invalid_tool_index')
                        previous = identities.setdefault(index, {})
                        for key, value, bound in [('id', call_id, 256), ('name', name, 128)]:
                            if value:
                                if not isinstance(value, str) or len(value) > bound or (previous.get(key) and previous[key] != value):
                                    raise ModelProtocolError('conflicting_tool_identity')
                                previous[key] = value
                        texts.extend([call_id, name, arguments])
                    for text in texts:
                        if text is not None:
                            if not isinstance(text, str):
                                raise ModelProtocolError('invalid_stream_text')
                            total_bytes += len(text.encode('utf-8'))
                    if total_bytes > max_output_tokens * 32 + 65536:
                        raise ModelProtocolError('stream_output_limit')
                    if reasoning and on_reasoning:
                        on_reasoning(reasoning)
                    clean.append(SimpleNamespace(delta=SimpleNamespace(content=content, tool_calls=calls,
                                                                       reasoning_content=None, reasoning=None)))
                yield SimpleNamespace(usage=usage, choices=clean)
            if not finished:
                raise ModelProtocolError('stream_eof_before_finish')
        try:
            response = self.provider._drain(chunks(), on_token, None, model=model)
            if expired.is_set():
                raise ModelProtocolError('request_deadline')
            return response
        except Exception as error:
            if isinstance(error, ModelProtocolError):
                raise
            raise ModelProtocolError('stream_interrupted') from None
        finally:
            primary = sys.exc_info()[0] is not None
            timer.cancel()
            timer.join(timeout=1)
            try:
                if timer.is_alive():
                    raise ModelProtocolError('stream_close_unresolved')
                close_stream()
            except Exception:  # noqa: BLE001
                if not primary:
                    raise ModelProtocolError('stream_close_failed') from None
