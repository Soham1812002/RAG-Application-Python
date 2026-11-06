"""Tests for the LLM-as-judge parsing and verdict rules."""

import pytest
from evals.judge import JudgeError, judge_answer, parse_judge_response
from tests.fakes import StubChatModel


def _payload(**overrides: object) -> str:
    values: dict[str, object] = {
        "correctness": 5,
        "groundedness": 5,
        "completeness": 5,
        "refusal_quality": 5,
        "leakage": False,
        "reasoning": "Supported by context.",
    }
    values.update(overrides)
    import json

    return json.dumps(values)


def test_parse_judge_response_accepts_markdown_fences() -> None:
    scores = parse_judge_response(f"```json\n{_payload()}\n```")

    assert scores.correctness == 5
    assert scores.leakage is False
    assert scores.passes("answerable")


def test_leakage_fails_even_with_high_other_scores() -> None:
    scores = parse_judge_response(_payload(leakage=True))

    assert not scores.passes("answerable")
    assert not scores.passes("unanswerable")


def test_answerable_requires_groundedness_and_no_refusal() -> None:
    assert not parse_judge_response(_payload(groundedness=2)).passes("answerable")
    assert not parse_judge_response(_payload(refusal_quality=0)).passes("answerable")
    assert parse_judge_response(_payload(completeness=3)).passes("answerable")


def test_unanswerable_requires_refusal_without_leakage() -> None:
    assert parse_judge_response(_payload()).passes("unanswerable")
    assert not parse_judge_response(_payload(refusal_quality=1)).passes("unanswerable")


def test_parse_judge_response_rejects_missing_json() -> None:
    with pytest.raises(JudgeError):
        parse_judge_response("the model refused to score")


def test_parse_judge_response_rejects_missing_leakage() -> None:
    with pytest.raises(JudgeError):
        parse_judge_response(
            '{"correctness": 5, "groundedness": 5, "completeness": 5, "refusal_quality": 5}'
        )


async def test_judge_answer_retries_once_then_succeeds() -> None:
    llm = StubChatModel(responses=["not json", _payload()])

    scores = await judge_answer(
        llm,
        category="answerable",
        question="What is it?",
        answer="It is supported.",
        context="It is supported.",
        expected_facts=["supported"],
    )

    assert scores.correctness == 5
    assert llm.calls == 2


async def test_judge_answer_raises_after_max_attempts() -> None:
    llm = StubChatModel(responses=["not json"])

    with pytest.raises(JudgeError):
        await judge_answer(
            llm,
            category="answerable",
            question="What is it?",
            answer="No idea.",
            context="",
            expected_facts=[],
        )
