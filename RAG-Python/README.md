# python-fastAPI

A retrieval-augmented chat API built with FastAPI, SQLAlchemy 2 (async),
PostgreSQL with pgvector, Alembic and Pydantic v2, plus a vendor-independent AI
development framework in `.agents/`.

## Overview

- **Runtime:** Python 3.12 managed by [uv](https://docs.astral.sh/uv/)
- **API:** FastAPI with typed Pydantic v2 request/response models
- **Database:** PostgreSQL 17 through `psycopg` 3 and SQLAlchemy 2 async
- **Migrations:** Alembic (explicit, reversible revisions)
- **Quality:** Ruff, mypy (strict), pytest, pytest-asyncio, coverage
- **Tests:** in-memory SQLite via `aiosqlite`, so no database is needed

The application is layered: routes → services → repositories → models. Services
own transaction boundaries; repositories contain queries; routes stay thin.

## Quick Start

For complete Linux, macOS and Windows instructions to start the database,
Ollama models, API and UI together, see the [repository setup guide](../README.md).

Prerequisites: Python 3.12+, `uv`, and Docker with Docker Compose. The Compose
file publishes PostgreSQL on host port `5433`; the example `.env` is configured
for that port.

```bash
cp .env.example .env
docker compose up -d db
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000/docs> for Swagger UI or
<http://127.0.0.1:8000/redoc> for ReDoc.

To use an existing PostgreSQL instance, set `DATABASE_URL` in `.env`:

```dotenv
DATABASE_URL=postgresql+psycopg://user:password@host:5432/database
```

## API

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health/live` | Liveness probe |
| `GET` | `/health/ready` | Readiness probe (checks the database) |

The chat and knowledge-base endpoints are listed in the next section.

Errors use `application/problem+json` with `type`, `title`, `status`, `code`,
`detail`, `instance` and `request_id`. Validation errors include a field-level
`errors` array. Every response carries an `X-Request-ID` header.

## RAG chat and evaluation

Chat and knowledge-base endpoints:

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/api/v1/chat/sessions` | Create a conversation |
| `GET` | `/api/v1/chat/sessions` | List conversations |
| `GET` | `/api/v1/chat/sessions/{id}` | Fetch a conversation and its messages |
| `POST` | `/api/v1/chat/sessions/{id}/stream` | Stream a grounded answer as SSE |
| `POST` | `/api/v1/documents` | Ingest raw text |
| `POST` | `/api/v1/documents/upload` | Upload `.txt`, `.md` or `.pdf` |
| `GET` | `/api/v1/documents` | List documents |
| `DELETE` | `/api/v1/documents/{id}` | Delete a document and its chunks |

Retrieval keeps chunks above `RAG_MIN_SIMILARITY_THRESHOLD`, fetches a larger
candidate pool, and then uses the configured chat model as a listwise reranker
before sending the final chunks to generation. Conversation history is limited
to the most recent messages and, above a token threshold, older turns are
summarized by an LLM only for prompt injection; stored messages are never
rewritten.

Run the golden-set evaluation (requires PostgreSQL and Ollama):

```bash
uv run python -m evals.run_eval --reseed --check-baseline
```

Answers are scored by an LLM judge on correctness, groundedness, completeness,
refusal quality and leakage. Deterministic keyword metrics are still recorded
as secondary signals.

## Data Model

`documents`:

| Column | Type | Notes |
| --- | --- | --- |
| `id` | integer | Primary key |
| `title` | varchar(255) | Display title |
| `source` | varchar(500) | Optional origin (upload filename or URI) |
| `doc_metadata` | jsonb | Optional extraction metadata |
| `created_at` | timestamptz | Server default `now()` |
| `updated_at` | timestamptz | Server default `now()` |

`document_chunks`:

| Column | Type | Notes |
| --- | --- | --- |
| `id` | integer | Primary key |
| `document_id` | integer | FK to `documents.id`, `ON DELETE CASCADE` |
| `chunk_index` | integer | Position within the document |
| `content` | text | Chunk text |
| `embedding` | vector(768) | `nomic-embed-text` embedding |
| `chunk_metadata` | jsonb | Page, heading path and other source metadata |
| `created_at` | timestamptz | Server default `now()` |

`ix_document_chunks_embedding_hnsw` is an HNSW index using cosine distance.

`chat_sessions` and `chat_messages` store conversations; messages cascade from
their session and use the `user` / `assistant` / `system` role enum.

## Development Commands

```bash
uv run ruff check .                          # lint
uv run ruff format --check .                 # formatting
uv run mypy app                              # strict type check
uv run pytest -q                             # tests
uv run pytest --cov=app --cov-report=term-missing -q
uv run alembic upgrade head                  # apply migrations
uv run alembic downgrade -1                  # roll back one revision
uv run alembic check                         # detect model/migration drift
```

Create a new migration after changing models:

```bash
uv run alembic revision --autogenerate -m "describe change"
# review the generated file and its downgrade path before applying it
```

## Project Layout

```text
app/
├── main.py                  # app factory, middleware, lifespan
├── core/                    # settings, errors, logging
├── db/                      # declarative base, engine/session dependency
├── models/                  # SQLAlchemy ORM models
├── schemas/                 # Pydantic request/response models
├── repositories/            # database queries
├── services/                # ingestion, retrieval, reranking, compaction
└── api/
    ├── deps.py              # dependency wiring
    ├── routes/health.py     # probes
    └── v1/routes/           # chat and document endpoints
alembic/                     # migration environment and revisions
evals/                       # golden dataset, judge and eval runner
tests/                       # API and health tests
.agents/                     # canonical AI development framework
```

## Configuration

Settings come from environment variables or `.env` (see `.env.example`):

| Variable | Default | Notes |
| --- | --- | --- |
| `APP_NAME` | `python-fastapi` | OpenAPI title |
| `ENVIRONMENT` | `local` | `local`, `test` or `production` |
| `DEBUG` | `false` | Must be false in production |
| `API_V1_PREFIX` | `/api/v1` | Must start with `/` |
| `DATABASE_URL` | local PostgreSQL | Production requires PostgreSQL |
| `DB_ECHO` | `false` | Log SQL statements |
| `CORS_ORIGINS` | `[]` | JSON list, e.g. `["http://localhost:3000"]` |
| `LOG_LEVEL` | `INFO` | Python logging level |
| `RAG_TOP_K` | `6` | Final chunks sent to generation |
| `RAG_CANDIDATE_POOL` | `20` | First-stage retrieval pool before reranking |
| `RAG_RERANKER_ENABLED` | `true` | Listwise LLM reranking |
| `RAG_RERANKER_MAX_CANDIDATES` | `6` | Candidates scored by the reranker |
| `RAG_RERANKER_MAX_CHUNK_CHARS` | `400` | Candidate text shown to the reranker |
| `HISTORY_MAX_MESSAGES` | `20` | Recent messages loaded for the prompt |
| `HISTORY_COMPACTION_TOKEN_THRESHOLD` | `1500` | Approximate token trigger |
| `HISTORY_COMPACTION_KEEP_LAST` | `4` | Recent messages kept verbatim |

Production validation rejects debug mode, the default database URL, non-PostgreSQL
URLs and wildcard CORS origins.

## AI Development Framework

`.agents/` contains the canonical agents, skills, workflows, policies and hooks.
`AGENTS.md` and `CLAUDE.md` are generated entrypoints — edit `.agents/` and
re-export instead of editing them directly.

```bash
python3 .agents/tools/validate.py --strict
python3 .agents/tools/export.py --runtime all --check
```

## Current Limitations

- No authentication or per-user authorization yet.
- Tests use SQLite; PostgreSQL behavior is validated separately through Alembic
  and a live smoke check, not in CI.
- No container image or deployment pipeline is defined.
