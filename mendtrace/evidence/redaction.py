"""Explicit known-value and structured-field redaction, including chunk boundaries."""
import re

PRIVATE_FIELDS = frozenset({'api_key', 'apikey', 'access_token', 'token', 'authorization', 'password',
                            'secret', 'credentials', 'environment', 'env', 'headers'})
REASONING_FIELDS = frozenset({'reasoning', 'reasoning_content', 'chain_of_thought'})


class Redactor:
    def __init__(self, known_values=()):
        values = tuple(known_values)
        if len(values) > 128 or any(not isinstance(value, str) or not value or len(value.encode('utf-8')) > 4096 for value in values):
            raise ValueError('invalid bounded known-credential list')
        self.values = tuple(sorted({value.encode('utf-8') for value in values}, key=len, reverse=True))
        self.maximum = max(map(len, self.values), default=1)
        self.pattern = re.compile(b'|'.join(re.escape(value) for value in self.values)) if self.values else None
        self.marker = b'[REDACTED]' if not any(value in b'[REDACTED]' for value in self.values) else b''

    def text(self, value):
        if not isinstance(value, str):
            raise TypeError('text redaction requires a string')
        raw = value.encode('utf-8')
        return (self.pattern.sub(self.marker, raw) if self.pattern else raw).decode('utf-8')

    def sanitize(self, value):
        if isinstance(value, dict):
            result = {}
            for key, item in value.items():
                if not isinstance(key, str):
                    raise TypeError('audit object keys must be text')
                normalized = key.casefold().replace('-', '_')
                if normalized in REASONING_FIELDS:
                    continue
                result[self.text(key)] = self.marker.decode() if normalized in PRIVATE_FIELDS else self.sanitize(item)
            return result
        if isinstance(value, (list, tuple)):
            return [self.sanitize(item) for item in value]
        if isinstance(value, str):
            return self.text(value)
        if value is None or type(value) in (bool, int, float):
            return value
        raise ValueError('unsupported audit payload type')

    def stream(self):
        return StreamRedactor(self)


class StreamRedactor:
    def __init__(self, redactor):
        self.redactor = redactor
        self.tail = b''

    def feed(self, chunk=b'', *, final=False):
        if not isinstance(chunk, bytes):
            raise TypeError('capture stream must yield bytes')
        if self.redactor.pattern is None:
            return chunk
        data = self.tail + chunk
        safe = len(data) if final else max(0, len(data) - self.redactor.maximum + 1)
        output = bytearray()
        position = 0
        for match in self.redactor.pattern.finditer(data):
            if match.start() >= safe:
                break
            output.extend(data[position:match.start()])
            output.extend(self.redactor.marker)
            position = match.end()
        if position < safe:
            output.extend(data[position:safe])
            position = safe
        self.tail = data[position:]
        return bytes(output)
