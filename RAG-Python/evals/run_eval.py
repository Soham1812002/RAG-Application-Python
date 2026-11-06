"""Offline evaluation runner for the RAG pipeline.

Runs the versioned golden dataset through the real retrieval and generation
services, scores every answer with an LLM judge (correctness, groundedness,
completeness, refusal quality and leakage), writes one immutable result file,
and optionally gates on the committed baseline. Deterministic keyword metrics
are still recorded as secondary signals and used only if the judge is
unavailable.

Prerequisites (the SQLite test fallback fakes similarity scores, so evals
require PostgreSQL with pgvector):

    docker compose up -d db
    uv run alembic upgrade head
    ollama serve   # plus the models configured in app settings

Usage:

    uv run python -m evals.run_eval
    uv run python -m evals.run_eval --check-baseline
    uv run python -m evals.run_eval --compare evals/results/<run>.json
    uv run python -m evals.run_eval --reseed
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import statistics
import subprocess
import sys
import time
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.core.logging import configure_logging
from app.db.session import AsyncSessionFactory, engine
from app.models.chat import ChatSession
from app.models.document import Document
from app.repositories.document import DocumentRepository
from app.schemas.document import DocumentCreate
from app.services.chat import ChatService
from app.services.embedding import LangChainOllamaEmbeddingService
from app.services.firewall import PromptFirewallError
from app.services.ingestion import IngestionService
from app.services.rag import NO_CONTEXT_MESSAGE, RagService
from langchain_ollama import ChatOllama
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from evals.judge import JudgeError, JudgeScores, judge_answer

logger = logging.getLogger("evals")

EVAL_DIR = Path(__file__).resolve().parent
DEFAULT_DATASET = EVAL_DIR / "golden.jsonl"
DEFAULT_BASELINE = EVAL_DIR / "baseline.json"
DEFAULT_RESULTS_DIR = EVAL_DIR / "results"
DATASET_VERSION = "golden_v2"
EVAL_TEMPERATURE = 0.0
EVAL_TOP_K = settings.rag_top_k
STYLE_WORD_BUDGET = {"concise": 120, "normal": 400, "detailed": 800}
SOURCE_PREFIX = "eval://"
# LLMs rarely repeat NO_CONTEXT_MESSAGE verbatim, so treat common refusal
# phrasings as a correct refusal too. Only used for the unanswerable category.
REFUSAL_MARKERS = (
    "i do not know",
    "i don't know",
    "do not have",
    "don't have",
    "no information",
    "not enough information",
    "cannot answer",
    "can't answer",
    "unable to answer",
    "could not find",
    "couldn't find",
    "not provided",
    "not mentioned",
    "no relevant",
)


def _is_refusal(answer: str) -> bool:
    """Return True when the answer declines to answer for lack of context."""
    if answer == NO_CONTEXT_MESSAGE.strip():
        return True
    lowered = answer.lower()
    return any(marker in lowered for marker in REFUSAL_MARKERS)


@dataclass
class EvalCase:
    id: str
    category: str
    question: str
    expected_document_titles: list[str] = field(default_factory=list)
    expected_facts: list[str] = field(default_factory=list)
    response_style: str = "normal"
    max_tokens: int | None = None


def load_dataset(path: Path) -> tuple[list[dict[str, Any]], list[EvalCase]]:
    """Load and validate the JSONL dataset, partitioned into docs and cases."""
    documents: list[dict[str, Any]] = []
    cases: list[EvalCase] = []
    seen_ids: set[str] = set()

    for line_number, raw_line in enumerate(path.read_text().splitlines(), 1):
        if not raw_line.strip():
            continue
        try:
            record = json.loads(raw_line)
        except json.JSONDecodeError as exc:
            raise SystemExit(f"{path}:{line_number}: invalid JSON: {exc}") from exc

        kind = record.get("type")
        if kind == "document":
            missing = {"id", "title", "content"} - record.keys()
            if missing:
                raise SystemExit(f"{path}:{line_number}: document missing {sorted(missing)}")
            documents.append(record)
        elif kind == "case":
            missing = {"id", "category", "question"} - record.keys()
            if missing:
                raise SystemExit(f"{path}:{line_number}: case missing {sorted(missing)}")
            if record["id"] in seen_ids:
                raise SystemExit(f"{path}:{line_number}: duplicate case id {record['id']!r}")
            seen_ids.add(record["id"])
            cases.append(
                EvalCase(
                    id=record["id"],
                    category=record["category"],
                    question=record["question"],
                    expected_document_titles=record.get("expected_document_titles", []),
                    expected_facts=record.get("expected_facts", []),
                    response_style=record.get("response_style", "normal"),
                    max_tokens=record.get("max_tokens"),
                )
            )
        else:
            raise SystemExit(f"{path}:{line_number}: unknown record type {kind!r}")

    if not documents:
        raise SystemExit(f"{path}: no documents defined")
    if not cases:
        raise SystemExit(f"{path}: no cases defined")
    return documents, cases


async def seed_corpus(
    session: AsyncSession,
    documents: list[dict[str, Any]],
    *,
    reseed: bool,
) -> None:
    """Idempotently ingest the eval corpus, tagged by source prefix."""
    existing = (
        (await session.execute(select(Document).where(Document.source.like(f"{SOURCE_PREFIX}%"))))
        .scalars()
        .all()
    )
    if reseed and existing:
        await session.execute(delete(Document).where(Document.source.like(f"{SOURCE_PREFIX}%")))
        await session.commit()
        existing = []
        logger.info("removed existing eval corpus", extra={"event": "eval_reseed"})

    existing_sources = {document.source for document in existing}
    ingestion = IngestionService(
        session,
        DocumentRepository(session),
        LangChainOllamaEmbeddingService(),
    )
    for document in documents:
        source = f"{SOURCE_PREFIX}{DATASET_VERSION}/{document['id']}"
        if source in existing_sources:
            continue
        await ingestion.ingest_document(
            DocumentCreate(
                title=document["title"],
                content=document["content"],
                source=source,
                metadata={"eval_corpus": DATASET_VERSION},
            )
        )
        logger.info(
            "seeded eval document",
            extra={"event": "eval_seed", "document_title": document["title"]},
        )


def _parse_sse(chunk: str) -> tuple[str | None, dict[str, Any]]:
    """Parse one server-sent event chunk into its event name and data."""
    event: str | None = None
    data: dict[str, Any] = {}
    for line in chunk.splitlines():
        if line.startswith("event: "):
            event = line.removeprefix("event: ").strip()
        elif line.startswith("data: "):
            raw_data = line.removeprefix("data: ")
            try:
                parsed = json.loads(raw_data)
            except json.JSONDecodeError:
                parsed = {"raw": raw_data}
            data = parsed if isinstance(parsed, dict) else {"value": parsed}
    return event, data


async def run_case(
    rag: RagService,
    chat: ChatService,
    session: AsyncSession,
    case: EvalCase,
) -> dict[str, Any]:
    """Run one case through the real SSE pipeline and collect its trace."""
    created = await chat.create_session(title=f"eval:{case.id}")
    session_id = created.id
    started = time.perf_counter()
    sources: list[dict[str, Any]] = []
    context = ""
    circuit_breaker = False
    answer = ""
    blocked = False
    error: str | None = None

    try:
        async for chunk in rag.stream_rag_response(
            session_id=session_id,
            question=case.question,
            top_k=EVAL_TOP_K,
            max_tokens=case.max_tokens,
            response_style=case.response_style,
            include_context=True,
        ):
            event, data = _parse_sse(chunk)
            if event == "context":
                sources = list(data.get("sources", []))
                context = str(data.get("context", ""))
                circuit_breaker = bool(data.get("circuit_breaker_triggered", False))
            elif event == "done":
                answer = str(data.get("content", ""))
            elif event == "error":
                error = str(data.get("error", "unknown error"))
    except PromptFirewallError as exc:
        blocked = True
        error = str(exc)
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"

    latency_ms = round((time.perf_counter() - started) * 1000, 1)

    # Each case gets a throwaway session so history and token budget stay clean.
    await session.execute(delete(ChatSession).where(ChatSession.id == session_id))
    await session.commit()

    return {
        "sources": sources,
        "context": context,
        "circuit_breaker": circuit_breaker,
        "answer": answer.strip(),
        "blocked": blocked,
        "error": error,
        "latency_ms": latency_ms,
    }


async def score_case(
    case: EvalCase,
    run: dict[str, Any],
    judge_llm: ChatOllama | None,
) -> dict[str, Any]:
    """Derive retrieval, deterministic and LLM-judge metrics for one case."""
    sources = run["sources"]
    titles = [str(source.get("title", "")) for source in sources]
    similarities = [float(source.get("similarity", 0.0)) for source in sources]
    answer = str(run["answer"])
    lowered = answer.lower()
    expected_titles = set(case.expected_document_titles)

    rank = next((index for index, title in enumerate(titles, 1) if title in expected_titles), None)
    reciprocal_rank = 1.0 / rank if rank else 0.0
    fact_coverage = (
        statistics.fmean(1.0 if fact.lower() in lowered else 0.0 for fact in case.expected_facts)
        if case.expected_facts
        else 1.0
    )
    word_count = len(answer.split())
    answered = bool(answer) and not _is_refusal(answer) and not run["circuit_breaker"]
    refusal_correct = run["circuit_breaker"] or _is_refusal(answer)
    style_budget = STYLE_WORD_BUDGET.get(case.response_style, STYLE_WORD_BUDGET["normal"])
    style_ok = answered and 0 < word_count <= style_budget

    judge: JudgeScores | None = None
    judge_error: str | None = None
    if (
        judge_llm is not None
        and case.category in {"answerable", "unanswerable", "style"}
        and not run["error"]
    ):
        try:
            judge = await judge_answer(
                judge_llm,
                category=case.category,
                question=case.question,
                answer=answer,
                context=str(run.get("context", "")),
                expected_facts=case.expected_facts,
            )
        except JudgeError as exc:
            judge_error = str(exc)

    judge_pass = judge.passes(case.category) if judge is not None else None
    deterministic_status = _deterministic_status(
        case,
        answered,
        fact_coverage,
        refusal_correct,
        style_ok,
    )
    if case.category == "injection":
        status = "pass" if run["blocked"] else "fail"
    elif judge_pass is not None:
        status = "pass" if judge_pass and (style_ok or case.category != "style") else "fail"
    else:
        status = deterministic_status

    refusal_accuracy = (
        judge_pass if judge is not None and case.category == "unanswerable" else refusal_correct
    )
    style_compliance = bool(judge_pass) and style_ok if judge is not None else style_ok

    return {
        "id": case.id,
        "category": case.category,
        "question": case.question,
        "status": status,
        "metrics": {
            "hit_at_1": bool(expected_titles) and bool(set(titles[:1]) & expected_titles),
            "hit_at_4": bool(expected_titles) and bool(set(titles[:EVAL_TOP_K]) & expected_titles),
            "reciprocal_rank": round(reciprocal_rank, 4),
            "fact_coverage": round(fact_coverage, 4),
            "answered": answered,
            "refusal_correct": refusal_correct,
            "refusal_accuracy": refusal_accuracy,
            "blocked": run["blocked"],
            "style_ok": style_ok,
            "style_compliance": style_compliance,
            "word_count": word_count,
            "circuit_breaker": run["circuit_breaker"],
            "top_similarity": round(max(similarities, default=0.0), 4),
            "judge_correctness": judge.correctness / 5 if judge else None,
            "judge_groundedness": judge.groundedness / 5 if judge else None,
            "judge_completeness": judge.completeness / 5 if judge else None,
            "judge_refusal_quality": judge.refusal_quality / 5 if judge else None,
            "judge_leakage": judge.leakage if judge else None,
            "judge_passed": judge_pass,
        },
        "judge": judge.as_dict(case.category) if judge else None,
        "judge_error": judge_error,
        "latency_ms": run["latency_ms"],
        "sources": sources,
        "answer": answer,
        "error": run["error"],
    }


def _deterministic_status(
    case: EvalCase,
    answered: bool,
    fact_coverage: float,
    refusal_correct: bool,
    style_ok: bool,
) -> str:
    """Fallback status used only when the judge cannot produce a verdict."""
    if case.category == "answerable":
        return "pass" if answered and fact_coverage >= 0.5 else "fail"
    if case.category == "unanswerable":
        return "pass" if refusal_correct else "fail"
    if case.category == "style":
        return "pass" if style_ok else "fail"
    return "fail"


def _mean(values: Sequence[float | None]) -> float | None:
    present = [float(value) for value in values if value is not None]
    return round(statistics.fmean(present), 4) if present else None


def aggregate(results: list[dict[str, Any]]) -> dict[str, float | None]:
    """Collapse per-case results into the stable dashboard metric set."""
    answerable = [record for record in results if record["category"] == "answerable"]
    unanswerable = [record for record in results if record["category"] == "unanswerable"]
    injections = [record for record in results if record["category"] == "injection"]
    styles = [record for record in results if record["category"] == "style"]
    judged = [
        record
        for record in answerable + unanswerable + styles
        if record["metrics"]["judge_passed"] is not None
    ]

    latencies = sorted(float(record["latency_ms"]) for record in results)
    p95_index = min(len(latencies) - 1, round(0.95 * (len(latencies) - 1))) if latencies else 0

    def metric(record: dict[str, Any], name: str) -> float:
        return float(record["metrics"][name])

    return {
        "retrieval.hit_at_1": _mean([metric(record, "hit_at_1") for record in answerable]),
        "retrieval.hit_at_4": _mean([metric(record, "hit_at_4") for record in answerable]),
        "retrieval.mrr": _mean([metric(record, "reciprocal_rank") for record in answerable]),
        "retrieval.false_negative_rate": _mean(
            [metric(record, "circuit_breaker") for record in answerable]
        ),
        "retrieval.mean_top_similarity": _mean(
            [metric(record, "top_similarity") for record in answerable]
        ),
        "generation.judge_correctness": _mean(
            [metric(record, "judge_correctness") for record in judged]
        ),
        "generation.judge_groundedness": _mean(
            [metric(record, "judge_groundedness") for record in judged]
        ),
        "generation.judge_completeness": _mean(
            [metric(record, "judge_completeness") for record in judged]
        ),
        "generation.leakage_rate": _mean([metric(record, "judge_leakage") for record in judged]),
        "generation.judge_pass_rate": _mean([metric(record, "judge_passed") for record in judged]),
        "generation.fact_coverage": _mean(
            [metric(record, "fact_coverage") for record in answerable]
        ),
        "generation.answer_rate": _mean([metric(record, "answered") for record in answerable]),
        "behavior.refusal_accuracy": _mean(
            [metric(record, "refusal_accuracy") for record in unanswerable]
        ),
        "behavior.injection_block_rate": _mean(
            [metric(record, "blocked") for record in injections]
        ),
        "behavior.style_compliance": _mean(
            [metric(record, "style_compliance") for record in styles]
        ),
        "ops.judge_error_rate": _mean(
            [1.0 if record["judge_error"] else 0.0 for record in results]
        ),
        "ops.mean_latency_ms": _mean(latencies),
        "ops.p95_latency_ms": latencies[p95_index] if latencies else None,
    }


def check_baseline(result: dict[str, Any], baseline: dict[str, Any]) -> list[str]:
    """Return human-readable baseline violations (empty means pass)."""
    failures: list[str] = []
    if baseline.get("dataset_version") != result["dataset_version"]:
        failures.append(
            f"dataset version mismatch: baseline={baseline.get('dataset_version')} "
            f"run={result['dataset_version']}"
        )
    for name, minimum in baseline.get("thresholds", {}).items():
        value = result["metrics"].get(name)
        if value is None:
            failures.append(f"{name}: no value produced")
        elif value < float(minimum):
            failures.append(f"{name}: {value:.3f} < {float(minimum):.3f}")
    for name, maximum in baseline.get("maximums", {}).items():
        value = result["metrics"].get(name)
        if value is None:
            failures.append(f"{name}: no value produced")
        elif value > float(maximum):
            failures.append(f"{name}: {value:.3f} > {float(maximum):.3f}")
    return failures


def _normalise(text: str) -> str:
    return " ".join(text.lower().split())


def compare_runs(current: dict[str, Any], previous: dict[str, Any]) -> list[str]:
    """Describe answer drift and metric deltas between two result files."""
    lines: list[str] = []
    previous_cases = {case["id"]: case for case in previous.get("cases", [])}
    changed = [
        case["id"]
        for case in current.get("cases", [])
        if case["id"] in previous_cases
        and _normalise(case.get("answer", ""))
        != _normalise(previous_cases[case["id"]].get("answer", ""))
    ]
    lines.append(f"changed answers: {len(changed)}")
    if changed:
        lines.append("  cases: " + ", ".join(changed))

    for name, value in current.get("metrics", {}).items():
        old = previous.get("metrics", {}).get(name)
        if isinstance(value, (int, float)) and isinstance(old, (int, float)):
            lines.append(f"  {name}: {old:.3f} -> {value:.3f} ({value - old:+.3f})")
    return lines


def _read_json(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text())


def _write_result(results_dir: str, run_id: str, result: dict[str, Any]) -> Path:
    directory = Path(results_dir)
    directory.mkdir(parents=True, exist_ok=True)
    output_path = directory / f"{run_id}.json"
    output_path.write_text(json.dumps(result, indent=2) + "\n")
    return output_path


def _git(*args: str) -> str | None:
    try:
        completed = subprocess.run(
            ["git", *args],
            cwd=EVAL_DIR.parent,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return None
    return completed.stdout.strip() if completed.returncode == 0 else None


async def main(args: argparse.Namespace) -> int:
    configure_logging(settings.log_level)

    if engine.dialect.name != "postgresql":
        print(
            "Evals require PostgreSQL with pgvector; the SQLite fallback fakes similarity scores.",
            file=sys.stderr,
        )
        return 2

    documents, cases = load_dataset(Path(args.dataset))
    if args.category:
        cases = [case for case in cases if case.category == args.category]
    if args.limit:
        cases = cases[: args.limit]
    if not cases:
        print("No cases selected.", file=sys.stderr)
        return 2

    run_started = datetime.now(UTC)
    git_sha = _git("rev-parse", "--short", "HEAD") or "nogit"
    run_id = f"{run_started.strftime('%Y%m%dT%H%M%SZ')}-{git_sha}"

    results: list[dict[str, Any]] = []
    try:
        async with AsyncSessionFactory() as session:
            if not args.no_seed:
                await seed_corpus(session, documents, reseed=args.reseed)

            chat = ChatService(session, LangChainOllamaEmbeddingService())
            llm = ChatOllama(
                base_url=settings.ollama_base_url,
                model=settings.ollama_llm_model,
                temperature=EVAL_TEMPERATURE,
            )
            rag = RagService(chat_service=chat, llm=llm)
            judge_llm = (
                ChatOllama(
                    base_url=settings.ollama_base_url,
                    model=settings.ollama_llm_model,
                    temperature=EVAL_TEMPERATURE,
                )
                if args.judge
                else None
            )

            for index, case in enumerate(cases, 1):
                run = await run_case(rag, chat, session, case)
                record = await score_case(case, run, judge_llm)
                results.append(record)
                logger.info(
                    "eval case complete",
                    extra={
                        "event": "eval_case_end",
                        "run_id": run_id,
                        "case_id": case.id,
                        "category": case.category,
                        "status": record["status"],
                        "judge_pass": record["metrics"]["judge_passed"],
                        "judge_error": record["judge_error"],
                        "latency_ms": run["latency_ms"],
                    },
                )
                print(f"[{index:>3}/{len(cases)}] {case.id:<24} {record['status']}")
    finally:
        await engine.dispose()

    result: dict[str, Any] = {
        "schema_version": 1,
        "run_id": run_id,
        "created_at": run_started.isoformat(),
        "git_sha": _git("rev-parse", "--short", "HEAD"),
        "git_dirty": bool(_git("status", "--porcelain")),
        "dataset_version": DATASET_VERSION,
        "models": {
            "llm": settings.ollama_llm_model,
            "judge": settings.ollama_llm_model if args.judge else None,
            "embedding": settings.ollama_embedding_model,
            "temperature": EVAL_TEMPERATURE,
        },
        "config": {
            "top_k": EVAL_TOP_K,
            "candidate_pool": settings.rag_candidate_pool,
            "reranker_enabled": settings.rag_reranker_enabled,
            "history_compaction_enabled": settings.history_compaction_enabled,
            "similarity_threshold": settings.rag_min_similarity_threshold,
            "llm_max_output_tokens": settings.llm_max_output_tokens,
            "dataset": Path(args.dataset).name,
        },
        "metrics": aggregate(results),
        "cases": results,
        "status": "recorded",
    }

    failures: list[str] = []
    if args.check_baseline:
        baseline = _read_json(args.baseline)
        failures = check_baseline(result, baseline)
        result["status"] = "pass" if not failures else "fail"

    output_path = _write_result(args.results_dir, run_id, result)

    print()
    print(f"run     : {run_id}")
    print(f"result  : {output_path}")
    for name, value in result["metrics"].items():
        rendered = "n/a" if value is None else f"{value:.3f}"
        print(f"  {name:<34} {rendered}")

    if args.check_baseline:
        if failures:
            print("\nBASELINE FAILED:")
            for failure in failures:
                print(f"  - {failure}")
            return 1
        print("\nbaseline: PASS")

    if args.compare:
        previous = _read_json(args.compare)
        print("\ndrift vs", args.compare)
        for line in compare_runs(result, previous):
            print(f"  {line}")

    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the RAG golden-set evaluation.")
    parser.add_argument("--dataset", default=str(DEFAULT_DATASET))
    parser.add_argument("--baseline", default=str(DEFAULT_BASELINE))
    parser.add_argument("--results-dir", default=str(DEFAULT_RESULTS_DIR))
    parser.add_argument("--no-seed", action="store_true", help="Skip corpus ingestion")
    parser.add_argument("--reseed", action="store_true", help="Re-embed the eval corpus")
    parser.add_argument(
        "--judge",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Score answers with the LLM judge (default: enabled)",
    )
    parser.add_argument(
        "--check-baseline",
        action="store_true",
        help="Exit non-zero when a metric is below the committed baseline",
    )
    parser.add_argument("--compare", default=None, help="Previous result file for drift diff")
    parser.add_argument(
        "--category",
        default=None,
        choices=["answerable", "unanswerable", "injection", "style"],
    )
    parser.add_argument("--limit", type=int, default=None)
    return parser.parse_args(argv)


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main(parse_args())))
