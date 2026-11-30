"""MendTrace - Minimal AI coding agent inspired by Claude Code's architecture."""

__version__ = "0.1.0"

from mendtrace.agent import Agent
from mendtrace.config import Config
from mendtrace.llm import LLM
from mendtrace.tools import ALL_TOOLS

__all__ = ["ALL_TOOLS", "LLM", "Agent", "Config", "__version__"]
