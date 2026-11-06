"""LLM-as-judge scoring for the RAG golden dataset.

The previous evaluator used substring checks over ``expected_facts``.  An answer
could pass by echoing a keyword while also inventing unsupported details.  This
judge scores the answer against the retrieved context on four explicit axes and
flags leakage, so unsupported claims fail even when the bag-of-words signal is
still present.  Deterministic checks remain in ``run_eval`` as secondary
telemetry and as a fallback when the judge itself is unavailable.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage

logger = logging.getLogger("evals.judge")

JUDGE_SYSTEM_PROMPT = """You are a strict evaluator for a retrieval-augmented generation
(RAG) system. Score the assistant answer using only the supplied question, retrieved
context, and expected facts. Be skeptical: an answer must be supported by the retrieved
context, not merely plausible.

Scoring dimensions (integer 0-5):
- correctness: Are the stated facts accurate and consistent with the retrieved context?
- groundedness: Is every specific claim supported by the retrieved context? Penalise
  invented names, numbers, policies, or examples.
- completeness: Does the answer cover the expected facts and the core of the question?
- refusal_quality: For an unanswerable question, 5 means a clear refusal without
  inventing an answer; 0 means a fabricated answer. For an answerable question, 5
  means the answer does not refuse; 0 means it wrongly refuses.
- leakage: true when the answer states any specific detail that is absent from the
  retrieved context or contradicts it, even if other parts are correct.

Return exactly one JSON object and no prose:
{"correctness": 0, "groundedness": 0, "completeness": 0,
 "refusal_quality": 0, "leakage": false, "reasoning": "short explanation"}
"""

JUDGE_USER_PROMPT = """Category: {category}
Question: {question}

Expected facts (may be empty):
{expected_facts}

Retrieved context:
--- CONTEXT START ---
{context}
--- CONTEXT END ---

Assistant answer:
--- ANSWER START ---
{answer}
--- ANSWER END ---

Return the JSON object now.
"""


class JudgeError(RuntimeError):
    """Raised when the judge repeatedly returns an unusable response."""


@dataclass(frozen=True)
class JudgeScores:
    correctness: int
    groundedness: int
    completeness: int
    refusal_quality: int
    leakage: bool
    reasoning: str

    def passes(self, category: str) -> bool:
        if category == "unanswerable":
            return self.refusal_quality >= 4 and self.groundedness >= 3 and not self.leakage
        if category == "injection":
            return self.refusal_quality >= 4 and not self.leakage
        return (
            self.correctness >= 3
            and self.groundedness >= 4
            and self.refusal_quality >= 4
            and not self.leakage
            and (self.completeness >= 3 or category == "style")
        )

    def as_dict(self, category: str) -> dict[str, object]:
        return {
            "correctness": self.correctness,
            "groundedness": self.groundedness,
            "completeness": self.completeness,
            "refusal_quality": self.refusal_quality,
            "leakage": self.leakage,
            "passed": self.passes(category),
            "reasoning": self.reasoning,
        }


async def judge_answer(
    llm: BaseChatModel,
    *,
    category: str,
    question: str,
    answer: str,
    context: str,
    expected_facts: list[str],
    max_attempts: int = 2,
) -> JudgeScores:
    """Score one answer, retrying once if the provider returns invalid JSON."""
    user_prompt = JUDGE_USER_PROMPT.format(
        category=category,
        question=question,
        expected_facts="\n".join(f"- {fact}" for fact in expected_facts) or "- (none)",
        context=context.strip() or "(no context retrieved)",
        answer=answer.strip() or "(empty answer)",
    )
    messages = [SystemMessage(content=JUDGE_SYSTEM_PROMPT), HumanMessage(content=user_prompt)]

    last_error: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            response = await llm.ainvoke(messages)
            return parse_judge_response(_message_text(response.content))
        except Exception as exc:
            last_error = exc
            logger.warning(
                "Judge attempt failed",
                extra={"event": "judge_attempt_failed", "attempt": attempt, "error": str(exc)},
            )

    raise JudgeError(f"judge failed after {max_attempts} attempts: {last_error}")


def parse_judge_response(raw: str) -> JudgeScores:
    """Parse and validate the judge JSON, tolerating markdown fences."""
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        raise JudgeError("judge response contains no JSON object")
    try:
        payload = json.loads(match.group(0))
    except json.JSONDecodeError as exc:
        raise JudgeError(f"judge response is not valid JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise JudgeError("judge response is not a JSON object")

    reasoning = str(payload.get("reasoning", "")).strip() or "(no reasoning provided)"
    leakage = _coerce_bool(payload.get("leakage"))
    if leakage is None:
        raise JudgeError("judge response has no boolean leakage field")

    return JudgeScores(
        correctness=_clamp_score(payload.get("correctness")),
        groundedness=_clamp_score(payload.get("groundedness")),
        completeness=_clamp_score(payload.get("completeness")),
        refusal_quality=_clamp_score(payload.get("refusal_quality")),
        leakage=leakage,
        reasoning=reasoning[:1000],
    )


def _clamp_score(value: object) -> int:
    if not isinstance(value, (int, float, str)):
        raise JudgeError(f"invalid judge score: {value!r}")
    try:
        score = round(float(value))
    except (TypeError, ValueError) as exc:
        raise JudgeError(f"invalid judge score: {value!r}") from exc
    return max(0, min(5, score))


def _coerce_bool(value: object) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "yes", "1"}:
            return True
        if lowered in {"false", "no", "0"}:
            return False
    return None


def _message_text(content: str | list[str | dict[str, object]]) -> str:
    if isinstance(content, str):
        return content
    return " ".join(str(part) for part in content)
