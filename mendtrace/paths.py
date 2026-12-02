"""Shared product state location (resolved before CLI configuration loading)."""
import os
from pathlib import Path


def state_home() -> Path:
    """Return explicit MENDTRACE_HOME or ~/.mendtrace; never read CoreCoder state."""
    configured = os.getenv("MENDTRACE_HOME")
    # Canonicalize the trusted HOME, including macOS /var -> /private/var.
    # Do not resolve .mendtrace or its children here: controlled checkpoint and
    # evidence writers must still reject links inside the application state.
    return Path(configured).expanduser().resolve() if configured else Path.home().resolve() / ".mendtrace"
