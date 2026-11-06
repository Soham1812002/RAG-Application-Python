"""Tests for LLM history compaction used only for prompt injection."""

from app.services.compaction import HistoryCompactor, estimate_tokens
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from tests.fakes import StubChatModel


def _history() -> list[BaseMessage]:
    return [
        HumanMessage(content="First question " * 20),
        AIMessage(content="First answer " * 20),
        HumanMessage(content="Second question " * 20),
        AIMessage(content="Second answer " * 20),
    ]


async def test_compaction_summarizes_old_messages_and_keeps_recent() -> None:
    llm = StubChatModel(responses=["The user is comparing deployment options."])
    compactor = HistoryCompactor(llm, token_threshold=10, keep_last=2)
    history = _history()

    compacted = await compactor.compact(history)

    assert len(compacted) == 3
    assert isinstance(compacted[0], SystemMessage)
    assert "The user is comparing deployment options." in str(compacted[0].content)
    assert compacted[1:] == history[-2:]
    assert llm.calls == 1


async def test_compaction_is_a_noop_below_threshold() -> None:
    llm = StubChatModel(responses=["unused"])
    compactor = HistoryCompactor(llm, token_threshold=10_000, keep_last=2)
    history = _history()

    compacted = await compactor.compact(history)

    assert compacted is history
    assert llm.calls == 0


async def test_compaction_is_a_noop_when_disabled() -> None:
    llm = StubChatModel(responses=["unused"])
    compactor = HistoryCompactor(llm, enabled=False, token_threshold=1, keep_last=1)
    history = _history()

    compacted = await compactor.compact(history)

    assert compacted is history
    assert llm.calls == 0


async def test_compaction_falls_back_when_llm_fails() -> None:
    llm = StubChatModel(raise_on_call=True)
    compactor = HistoryCompactor(llm, token_threshold=1, keep_last=2)
    history = _history()

    compacted = await compactor.compact(history)

    assert compacted is history


async def test_compaction_falls_back_on_empty_summary() -> None:
    llm = StubChatModel(responses=["   "])
    compactor = HistoryCompactor(llm, token_threshold=1, keep_last=2)
    history = _history()

    compacted = await compactor.compact(history)

    assert compacted is history


def test_estimate_tokens_uses_characters() -> None:
    messages: list[BaseMessage] = [HumanMessage(content="a" * 400)]
    assert estimate_tokens(messages) == 100
