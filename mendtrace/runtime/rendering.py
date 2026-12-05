"""Stable text compatibility; status is never inferred from text."""
from typing import Protocol


class TextResult(Protocol):
    @property
    def summary(self) -> str: ...


def render_tool_result(result: TextResult) -> str:
    return result.summary
