"""Shared product state location (resolved before CLI configuration loading)."""
import os
from pathlib import Path


def state_home() -> Path:
    """Return explicit MENDTRACE_HOME or ~/.mendtrace; never read CoreCoder state."""
    configured = os.getenv("MENDTRACE_HOME")
    return Path(configured).expanduser().resolve() if configured else Path.home() / ".mendtrace"
