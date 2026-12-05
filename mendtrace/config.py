"""Configuration - env vars and defaults."""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import TypedDict, cast
from urllib.parse import urlsplit


def _load_dotenv():
    """Load .env from cwd, walking up to home dir."""
    from dotenv import load_dotenv

    # search cwd first, then parent dirs up to ~
    env_path = Path(".env")
    if not env_path.exists():
        cur = Path.cwd()
        home = Path.home()
        while cur != home and cur != cur.parent:
            candidate = cur / ".env"
            if candidate.exists():
                env_path = candidate
                break
            cur = cur.parent
    load_dotenv(env_path, override=False)


class _ControlledArguments(TypedDict, total=False):
    model: str
    api_key: str
    base_url: str | None
    provider: str
    max_context_tokens: int
    fallback_models: tuple[str, ...]
    source_names: tuple[str, ...]
    output_parameter: str
    thinking_mode: str | None


@dataclass
class Config:
    model: str = "gpt-5.5"
    api_key: str = field(default="", repr=False)
    base_url: str | None = None
    max_tokens: int = 4096
    temperature: float = 0.0
    max_context_tokens: int = 128_000
    provider: str = "openai"
    fallback_models: tuple[str, ...] = ()
    thinking_mode: str | None = None

    def __post_init__(self):
        if self.thinking_mode not in (None, 'disabled'):
            raise ValueError('only explicit disabled thinking mode is supported')

    @classmethod
    def from_env(cls) -> "Config":
        # load .env if present (won't override existing env vars)
        _load_dotenv()
        # Compatibility is for the existing general chat only. Controlled task
        # configuration will be explicit and separate when that feature exists.
        def setting(name: str, default: str = "", *provider_names: str) -> str:
            for key in (f"MENDTRACE_{name}", f"CORECODER_{name}", *provider_names):
                value = os.getenv(key)
                if value:
                    return value
            return default

        return cls(
            model=setting("MODEL", "gpt-5.5"),
            api_key=setting("API_KEY", "", "OPENAI_API_KEY", "DEEPSEEK_API_KEY"),
            base_url=setting("BASE_URL", "", "OPENAI_BASE_URL") or None,
            max_tokens=int(setting("MAX_TOKENS", "4096")),
            temperature=float(setting("TEMPERATURE", "0")),
            max_context_tokens=int(setting("MAX_CONTEXT", "128000")),
            provider=setting("PROVIDER", "openai"),
            fallback_models=tuple(model.strip() for model in setting("FALLBACK_MODELS").split(",") if model.strip()),
            thinking_mode=setting('THINKING_MODE') or None,
        )


@dataclass(frozen=True)
class ControlledConfig:
    """Only explicit trusted input and process MENDTRACE_*; never walk target parents."""
    model: str = 'gpt-5.5'
    api_key: str = field(default='', repr=False)
    base_url: str | None = None
    provider: str = 'openai'
    max_context_tokens: int = 128000
    fallback_models: tuple[str, ...] = ()
    source_names: tuple[str, ...] = ()
    output_parameter: str = 'max_tokens'
    thinking_mode: str | None = None

    def __post_init__(self):
        if self.thinking_mode not in (None, 'disabled'):
            raise ValueError('only explicit disabled thinking mode is supported')
        if (not isinstance(self.model, str) or not self.model.strip() or len(self.model) > 128
                or self.provider not in {'openai', 'litellm'} or self.output_parameter not in {'max_tokens', 'max_completion_tokens'}
                or not isinstance(self.api_key, str)
                or len(self.api_key) > 8192 or any(ord(c) < 32 for c in self.api_key)):
            raise ValueError('invalid explicit controlled model configuration')
        if type(self.max_context_tokens) is not int or not 0 < self.max_context_tokens <= 10 ** 7:
            raise ValueError('finite model context window required')
        if self.base_url is not None:
            if not isinstance(self.base_url, str):
                raise TypeError('model endpoint must be text')
            endpoint = urlsplit(self.base_url)
            if endpoint.scheme not in {'http', 'https'} or not endpoint.hostname or endpoint.username or endpoint.password or endpoint.query or endpoint.fragment:
                raise ValueError('explicit model endpoint cannot contain credentials or query secrets')
        if not isinstance(self.fallback_models, (list, tuple)) or len(self.fallback_models) > 4:
            raise ValueError('bounded fallback models required')
        if any(not isinstance(model, str) or not model.strip() or len(model) > 128 for model in self.fallback_models):
            raise ValueError('invalid fallback model identifier')
        object.__setattr__(self, 'fallback_models', tuple(dict.fromkeys(self.fallback_models)))

    @classmethod
    def from_env(cls, *, env_file=None, environ=None, overrides=None):
        from dotenv import dotenv_values

        keys = {'model': 'MENDTRACE_MODEL', 'api_key': 'MENDTRACE_API_KEY', 'base_url': 'MENDTRACE_BASE_URL',
                'provider': 'MENDTRACE_PROVIDER', 'max_context_tokens': 'MENDTRACE_MAX_CONTEXT',
                'fallback_models': 'MENDTRACE_FALLBACK_MODELS', 'output_parameter': 'MENDTRACE_OUTPUT_PARAMETER',
                'thinking_mode': 'MENDTRACE_THINKING_MODE'}
        values = {}
        if env_file is not None:
            path = Path(env_file).absolute()
            if path.resolve() != path or path.is_symlink() or not path.is_file() or path.stat().st_size > 65536:
                raise ValueError('explicit bounded unlinked environment file required')
            values.update({key: value for key, value in dotenv_values(path, interpolate=False).items() if key in keys.values()})
        process = os.environ if environ is None else environ
        values.update({key: process[key] for key in keys.values() if key in process})
        arguments: dict[str, object] = {name: values[key] for name, key in keys.items() if values.get(key) not in (None, '')}
        if 'max_context_tokens' in arguments:
            try:
                arguments['max_context_tokens'] = int(str(arguments['max_context_tokens']))
            except (TypeError, ValueError):
                raise ValueError('invalid controlled context window') from None
        if 'fallback_models' in arguments:
            arguments['fallback_models'] = tuple(model.strip() for model in str(arguments['fallback_models']).split(',') if model.strip())
        overrides = overrides or {}
        if set(overrides) - set(keys):
            raise ValueError('unknown explicit controlled model setting')
        arguments.update(overrides)
        arguments['source_names'] = tuple(keys[name] for name in keys if name in arguments)
        return cls(**cast(_ControlledArguments, arguments))
