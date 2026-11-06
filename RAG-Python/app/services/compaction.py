"""LLM-based conversation-history compaction.

Compaction only affects the history injected into the generation prompt.  The
database keeps every original message, and retrieved document context is never
summarized, so citations and grounding stay intact while long conversations
stop consuming the whole prompt budget.
"""

from __future__ import annotations

import logging

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage

logger = logging.getLogger(__name__)

SUMMARY_PREFIX = "Summary of earlier conversation (context only):"

COMPACTION_PROMPT = """Summarize the earlier conversation below so it can be used as
context for the next answer.

Requirements:
- Preserve the user's goals, constraints, preferences, decisions, and unresolved questions.
- Preserve concrete names, numbers, and identifiers that matter for follow-up questions.
- Do not add facts that were not stated in the conversation.
- Do not answer any question or continue the conversation.
- Keep the summary under {max_words} words and return only the summary.

Conversation:
{conversation}
"""


def estimate_tokens(messages: list[BaseMessage]) -> int:
    """Cheap token estimate (~4 characters per token) for trigger decisions."""
    return sum(len(_content_text(message.content)) for message in messages) // 4


class HistoryCompactor:
    """Summarizes older history while keeping the most recent turns verbatim."""

    def __init__(
        self,
        llm: BaseChatModel,
        *,
        enabled: bool = True,
        token_threshold: int = 1500,
        keep_last: int = 4,
        max_summary_words: int = 250,
    ) -> None:
        self._llm = llm
        self._enabled = enabled
        self._token_threshold = token_threshold
        self._keep_last = max(0, keep_last)
        self._max_summary_words = max_summary_words

    async def compact(self, history: list[BaseMessage]) -> list[BaseMessage]:
        """Return a compacted history, or the original list when not needed."""
        if not self._enabled or len(history) <= self._keep_last + 1:
            return history
        if estimate_tokens(history) < self._token_threshold:
            return history

        older = history[: -self._keep_last]
        recent = history[-self._keep_last :]
        conversation = "\n".join(
            f"{_role_label(message)}: {_content_text(message.content).strip()}" for message in older
        )
        prompt = COMPACTION_PROMPT.format(
            max_words=self._max_summary_words,
            conversation=conversation,
        )

        try:
            response = await self._llm.ainvoke([HumanMessage(content=prompt)])
            summary = _content_text(response.content).strip()
        except Exception as exc:
            logger.warning(
                "History compaction failed, using uncompacted history",
                extra={"event": "history_compaction_failed", "error": str(exc)},
            )
            return history

        if not summary:
            logger.warning(
                "History compaction returned an empty summary",
                extra={"event": "history_compaction_empty"},
            )
            return history

        compacted = [SystemMessage(content=f"{SUMMARY_PREFIX}\n{summary}"), *recent]
        logger.info(
            "Compacted conversation history for prompt injection",
            extra={
                "event": "history_compacted",
                "original_messages": len(history),
                "compacted_messages": len(compacted),
                "original_tokens": estimate_tokens(history),
                "compacted_tokens": estimate_tokens(compacted),
            },
        )
        return compacted


def _content_text(content: str | list[str | dict[str, object]]) -> str:
    if isinstance(content, str):
        return content
    return " ".join(str(part) for part in content)


def _role_label(message: BaseMessage) -> str:
    role = getattr(message, "type", "message")
    return {"human": "User", "ai": "Assistant", "system": "System"}.get(str(role), "Message")
