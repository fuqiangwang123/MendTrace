"""Configuration - env vars and defaults."""

import os
from dataclasses import dataclass
from pathlib import Path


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


@dataclass
class Config:
    model: str = "gpt-5.5"
    api_key: str = ""
    base_url: str | None = None
    max_tokens: int = 4096
    temperature: float = 0.0
    max_context_tokens: int = 128_000
    provider: str = "openai"
    fallback_models: tuple[str, ...] = ()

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
        )
