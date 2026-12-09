# RAG backend

FastAPI serves document ingestion and conversational RAG. SQLAlchemy and Alembic
manage PostgreSQL 17 with pgvector. LangChain connects to Ollama for embeddings,
reranking, history summaries, and text or image-aware chat.

Follow the [local setup guide](../README.md) to start PostgreSQL, Ollama, the API,
and the UI. Run backend commands from `RAG-Python/`. Swagger UI is at
<http://localhost:8000/docs> and ReDoc is at <http://localhost:8000/redoc>.

## API

The table uses the default prefix `/api/v1`. Health endpoints are unversioned.
The API has no authentication or per-user authorization. Clients with API
access can read chat history and manage the shared document corpus.

| Method | Path | Behavior |
| --- | --- | --- |
| GET | `/health/live` | Checks that the API is running |
| GET | `/health/ready` | Checks the database connection |
| POST | `/api/v1/chat/sessions` | Creates a session with an optional title (201) |
| GET | `/api/v1/chat/sessions` | Lists session summaries with message counts |
| GET | `/api/v1/chat/sessions/{session_id}` | Returns session metadata and full message history, including stored image attachments |
| POST | `/api/v1/chat/sessions/{session_id}/stream` | Saves a prompt and streams the assistant response |
| POST | `/api/v1/documents` | Ingests JSON with `title`, `content`, and optional `source` and `metadata` (201) |
| POST | `/api/v1/documents/upload` | Ingests a multipart `file` and optional `title` (201) |
| GET | `/api/v1/documents` | Returns `items`, `total`, `limit`, and `offset` |
| GET | `/api/v1/documents/{document_id}` | Returns document metadata and chunk count |
| DELETE | `/api/v1/documents/{document_id}` | Deletes the document and its chunks (204) |

Both list endpoints take `limit` (1–100, default 20) and `offset` (default 0).
Document creation responses include a `Location` header. Uploads accept
`.txt`, `.md`, `.markdown`, or `.pdf`; PDF extraction requires selectable text.

### Streaming chat

Create a session, then substitute its ID in the streaming URL.

```bash
curl -N 'http://localhost:8000/api/v1/chat/sessions/1/stream?top_k=6' \
  -H 'Content-Type: application/json' \
  -d '{"content":"What does the handbook say about travel?","response_style":"concise"}'
```

- `content` is required (3–2,000 characters). Optional fields include
  `response_style` (`concise`, `normal`, `detailed`), `reasoning_effort`
  (`low`, `medium`, `high`), `max_tokens` (32–1,024, subject to server limits),
  and `images` (up to four strings, sent as image data URLs by the UI).
  The `top_k` query parameter accepts 1–20.
- `context` carries `sources` with chunk and document IDs, titles, and scores.
  A cache hit also includes `cached: true`. Each `token` carries a text
  fragment. `done` returns `message_id`, `session_id`, and saved `content`.
  Generation failures can emit `error`. Clients should treat EOF without
  `done` as an incomplete response.
- Before streaming, HTTP errors use `application/problem+json` with `type`,
  `title`, `status`, `code`, `detail`, `instance`, and `request_id`. Validation
  errors also carry an `errors` array. Use `X-Request-ID` to correlate responses
  with logs. Prompt rejection and per-IP-and-session rate limiting happen before
  the stream starts. The session token budget is checked inside the stream.

## Ingestion and retrieval

1. [Ingestion](app/services/ingestion.py) extracts or accepts text, runs the
   [structure-aware chunker](app/services/chunking.py), embeds chunks, and saves
   the document and its chunks in one transaction.
2. [Retrieval](app/repositories/chat.py) selects a candidate pool by pgvector
   cosine distance. With hybrid search enabled, PostgreSQL English full-text
   rank boosts scores **within that vector candidate pool**. The pipeline
   drops navigation chunks and filters the resulting scores against
   `RAG_MIN_SIMILARITY_THRESHOLD`.
3. [RAG orchestration](app/services/rag.py) optionally reranks the candidates
   with the chat model, then streams a response with the selected context.
   History compaction summarizes older turns for the prompt while preserving
   stored messages. Prompt history can reattach up to two recent user images
   before compaction. Image-aware turns need an Ollama model with vision support.
4. [Caches](app/services/cache.py) hold query embeddings and exact or semantic
   answers in memory. Answer cache lookups apply to text-only first turns and
   match on response style and reasoning effort. Cache keys omit `top_k` and
   `max_tokens`. Ingestion and deletion invalidate the answer cache in the
   current process. Each API worker has its own caches and rate limiter.

## Database and migrations

- `documents` owns metadata and cascades deletion to `document_chunks`.
  Chunks store source metadata and a 768-dimensional vector with an HNSW
  cosine index.
- `chat_sessions` owns `chat_messages`. Messages store user, assistant, or
  system roles. User attachments are stored in the nullable `images` JSON
  column and returned when fetching session details.
- [Revision 0006](alembic/versions/0006_add_chunk_fts_gin_index.py) adds the
  English full-text GIN index. [Revision 0007](alembic/versions/0007_add_images_to_chat_messages.py)
  adds the image column. Downgrading 0007 drops saved attachments. Back up
  data before a downgrade that drops data.

```bash
uv run alembic heads
uv run alembic upgrade head
uv run alembic check
```

Run `alembic check` against a migrated PostgreSQL database. For model changes,
generate a revision with `uv run alembic revision --autogenerate -m "describe change"`
and inspect both migration directions.

## Configuration

Values come from process environment variables or `.env`. Copy the
[local example](.env.example) for Compose and Vite. The table lists code defaults
from [Settings](app/core/config.py). All entries have defaults for local use.
Keep any real database credentials in local configuration.

| Setting | Code default | Purpose |
| --- | --- | --- |
| `APP_NAME` | `python-fastapi` | OpenAPI title |
| `ENVIRONMENT` | `local` | `local`, `test`, or `production` |
| `DEBUG` | `false` | Debug mode |
| `API_V1_PREFIX` | `/api/v1` | Route prefix starting with `/`. The current UI calls `/api/v1` directly |
| `DATABASE_URL` | Local PostgreSQL on port 5432 | SQLAlchemy URL. The example uses port 5433 for Compose |
| `DB_ECHO` | `false` | SQLAlchemy SQL logging |
| `CORS_ORIGINS` | `[]` | JSON array of browser origins. The example allows `http://localhost:5173` |
| `LOG_LEVEL` | `INFO` | Python logging level |
| `EMBEDDING_DIMENSION` | `768` | Declared embedding dimension. The current models and migrations fix the vector column at 768 independently |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server URL |
| `OLLAMA_EMBEDDING_MODEL` | `nomic-embed-text` | Model for indexing documents and embedding queries. Re-embed existing documents if changing models |
| `OLLAMA_LLM_MODEL` | `gemma4:e2b` | Model for generation, reranking, and compaction |
| `OLLAMA_REASONING_EFFORT` | `medium` | Default model reasoning level. The stream request schema defaults to `medium` independently |
| `OLLAMA_KEEP_ALIVE` | `30m` | How long Ollama keeps the chat model loaded |
| `PROMPT_CACHE_ENABLED` | `true` | Enable query embedding and answer caches |
| `PROMPT_CACHE_TTL_SECONDS` | `3600` | Expiration for both caches |
| `PROMPT_CACHE_MAX_ENTRIES` | `500` | Entry limit per cache and process |
| `PROMPT_CACHE_SEMANTIC_THRESHOLD` | `0.96` | Minimum cosine similarity for answer reuse |
| `RAG_TOP_K` | `6` | Default final chunk count |
| `RAG_CANDIDATE_POOL` | `20` | Retrieval pool before filtering and reranking |
| `RAG_HYBRID_SEARCH_ENABLED` | `true` | Add PostgreSQL English full-text rank to vector similarity |
| `RAG_HYBRID_KEYWORD_WEIGHT` | `0.3` | Weight for the full-text boost |
| `RAG_RERANKER_ENABLED` | `true` | Enable listwise LLM reranking |
| `RAG_RERANKER_MAX_CANDIDATES` | `6` | Maximum candidates passed to the reranker |
| `RAG_RERANKER_MAX_CHUNK_CHARS` | `400` | Maximum text per candidate passed to the reranker |
| `RAG_MIN_SIMILARITY_THRESHOLD` | `0.40` | Minimum retrieval score before reranking |
| `HISTORY_MAX_MESSAGES` | `20` | Recent messages loaded for prompt history |
| `HISTORY_COMPACTION_ENABLED` | `true` | Summarize older prompt history when over the threshold |
| `HISTORY_COMPACTION_TOKEN_THRESHOLD` | `1500` | Approximate token threshold that triggers compaction |
| `HISTORY_COMPACTION_KEEP_LAST` | `4` | Recent messages kept verbatim during compaction |
| `LLM_MAX_OUTPUT_TOKENS` | `512` | Base output cap. Style defaults vary and the generator counts streamed fragments |
| `SESSION_MAX_TOKENS_BUDGET` | `25000` | Approximate session budget from stored message text |
| `RATE_LIMIT_REQUESTS_PER_MINUTE` | `20` | Stream requests per client IP and session in a 60-second window |
| `PROMPT_MIN_LENGTH` | `3` | Minimum prompt length after cleaning. The request schema also enforces its own bounds |
| `PROMPT_MAX_LENGTH` | `2000` | Maximum prompt length after cleaning. The request schema also enforces its own bounds |

Production settings require a configured PostgreSQL URL and reject debug mode
and wildcard CORS origins.

## Verification and evaluation

```bash
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
uv run ty check
```

The [test suite](tests/) uses in-memory SQLite and model doubles. SQLite uses a
simplified retrieval path, so verify pgvector search, full-text scoring, and
migrations against PostgreSQL. Verify real image and text generation with Ollama.

Run the [golden-set evaluator](evals/run_eval.py) against migrated PostgreSQL
with Ollama running. Use a disposable database so the evaluation does not mix
with application documents.

```bash
uv run python -m evals.run_eval --limit 3
uv run python -m evals.run_eval --check-baseline
```

The runner seeds documents from [golden.jsonl](evals/golden.jsonl) and writes
JSON results to `evals/results/`. `--reseed` deletes and re-embeds the existing
`eval://` corpus. The LLM judge runs by default, with keyword metrics also
recorded. Use the full dataset and default judge for the
[baseline](evals/baseline.json) check.

See [agent instructions](AGENT.md) and the [framework guide](.agents/README.md)
for the repository workflows and documentation maintenance checks.
