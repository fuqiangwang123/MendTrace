"""One invocation means one provider attempt, with no hidden client retries."""
from dataclasses import dataclass
from typing import Protocol

from ..llm import LLMResponse


@dataclass(frozen=True)
class ModelCapabilities:
    context_window: int = 128000
    tool_calling: bool = True
    usage_available: bool = False

    def __post_init__(self):
        if type(self.context_window) is not int or not 0 < self.context_window <= 10 ** 7:
            raise ValueError('finite context window required')
        if type(self.tool_calling) is not bool or type(self.usage_available) is not bool:
            raise ValueError('explicit model capabilities required')


class ModelClient(Protocol):
    network_enabled: bool

    def chat_once(self, *, messages: list[dict], tools: list[dict] | None, model: str,
                  max_output_tokens: int, timeout: float, on_token=None, on_reasoning=None,
                  cancelled=None) -> LLMResponse:
        """Close the owned stream on every outcome. Cancellation is checked between chunks."""
        ...


class ChatModel(Protocol):
    def chat(self, messages, tools=None, on_token=None, on_reasoning=None) -> LLMResponse: ...
