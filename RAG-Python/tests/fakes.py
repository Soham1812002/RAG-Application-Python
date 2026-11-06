"""Shared deterministic chat-model test doubles."""

from typing import Any

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import Field


class StubChatModel(BaseChatModel):
    """Return canned text and record how many times it was invoked."""

    responses: list[str] = Field(default_factory=list)
    raise_on_call: bool = False
    calls: int = 0

    @property
    def _llm_type(self) -> str:
        return "stub-chat-model"

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        if self.raise_on_call:
            raise RuntimeError("stub model failure")
        index = min(self.calls, len(self.responses) - 1)
        text = self.responses[index] if self.responses else ""
        self.calls += 1
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=text))])
