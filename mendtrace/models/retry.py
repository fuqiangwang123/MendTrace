"""Bounded recovery classification; never infer retryability from provider messages."""
import math
import time
from dataclasses import dataclass
from email.utils import parsedate_to_datetime

from openai import APIConnectionError, APITimeoutError

from .single import ModelProtocolError


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 3
    retries_per_model: int = 1
    initial_delay: float = 0.5
    max_delay: float = 30
    jitter: float = 0.1

    def __post_init__(self):
        if (type(self.max_attempts) is not int or not 1 <= self.max_attempts <= 10
                or type(self.retries_per_model) is not int or not 0 <= self.retries_per_model <= 3):
            raise ValueError('bounded retry counts required')
        for value in (self.initial_delay, self.max_delay, self.jitter):
            if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                raise ValueError('bounded finite retry delay required')
        if self.max_delay > 60 or self.initial_delay > self.max_delay or self.jitter > 1:
            raise ValueError('retry delay exceeds trusted bound')


def classify_error(error):
    if isinstance(error, ModelProtocolError):
        code = str(error)
        return ('cancelled' if code == 'cancelled' else 'timeout' if code == 'request_deadline' else 'stream_interrupted'), False
    status = getattr(error, 'status_code', None)
    if status in (401, 403):
        return 'authentication', False
    if status == 429:
        return 'rate_limit', True
    if type(status) is int and 400 <= status < 500:
        return 'invalid_request', False
    if type(status) is int and 500 <= status < 600:
        return 'server_error', True
    if isinstance(error, (TimeoutError, APITimeoutError)):
        return 'timeout', True
    if isinstance(error, (ConnectionError, APIConnectionError)):
        return 'request_failed', True
    return 'client_error', False


def retry_after(error, *, now=time.time):
    headers = getattr(getattr(error, 'response', None), 'headers', None)
    value = headers.get('retry-after') if headers is not None else None
    if not isinstance(value, str) or len(value) > 128:
        return None
    try:
        delay = float(value)
    except ValueError:
        try:
            date = parsedate_to_datetime(value)
            if date.tzinfo is None:
                return None
            delay = date.timestamp() - now()
        except (ValueError, TypeError, OverflowError):
            return None
    return max(0, delay) if math.isfinite(delay) else None
