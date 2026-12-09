# Local RAG Application

A local document and image question-answering application with a React UI, FastAPI
service, PostgreSQL with pgvector, and Ollama-hosted models. This guide covers
the complete local development setup on Linux, macOS, and Windows.

## How the application works

The browser UI runs on Vite at `http://localhost:5173`. It calls the FastAPI
backend at `http://localhost:8000`. The backend stores documents, chunks,
embeddings, and chat history in PostgreSQL with the pgvector extension. Ollama
runs on the host at `http://localhost:11434` and serves both language and
embedding models locally.

Add PDF, Markdown, or text documents in the knowledge base, then ask Jarvis
questions grounded in the indexed text. The chat also accepts image attachments
when the configured Ollama model supports vision. The API streams responses
with server-sent events. Hybrid retrieval, LLM reranking, history compaction,
and first-turn answer caching are enabled by default.

## Prerequisites

- **Python 3.12 or newer** and [`uv`](https://docs.astral.sh/uv/). `uv sync --locked`
  creates the backend virtual environment and installs locked dependencies.
- **Node.js 22.12+** (or 20.19+) with npm. Node.js 24 LTS is a suitable choice.
  The frontend uses Vite 7, which requires Node.js 20.19+ or 22.12+.
- **Docker Engine with Docker Compose v2** on Linux, or **Docker Desktop** on
  macOS and Windows. Docker runs the PostgreSQL 17 + pgvector database.
- **Ollama** installed and running on the host. The two local models require
  several gigabytes of disk and memory. Allow additional memory for inference and
  context. CPU inference works but may be slower with larger models.
- Git is needed to clone/update the project, and a modern browser is needed to
  use the UI.

Use the official [Python downloads](https://www.python.org/downloads/) and
[Git downloads](https://git-scm.com/downloads) for installers when your OS does
not provide suitable packages.

### Install prerequisites by platform

#### Linux

1. Install Python 3.12+, Git, and Node.js from your distribution or the official
   [Python](https://www.python.org/downloads/), [Git](https://git-scm.com/downloads),
   and [Node.js](https://nodejs.org/en/download) installers. Use Node.js 22.12+
   or 24 LTS.
2. Install `uv`:

   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

   Open a new terminal after installation if `uv` is not on your `PATH`.
3. Install Docker Engine and the Compose plugin for your distribution using
   [Docker's Linux instructions](https://docs.docker.com/engine/install/).
   On Ubuntu/Debian, the Compose plugin package is `docker-compose-plugin`.
   Start Docker and make sure your account can run `docker` commands. Follow
   Docker's post-install instructions if it requires `sudo`.
4. Install Ollama and start its service:

   ```bash
   curl -fsSL https://ollama.com/install.sh | sh
   sudo systemctl enable --now ollama
   ```

   If the service is not configured for your distribution, start the Ollama
   server in its own terminal with `ollama serve`.

#### macOS

1. Install Python 3.12+, Git, and Node.js 22.12+ or 24 LTS using Homebrew or
   their official [Python](https://www.python.org/downloads/),
   [Git](https://git-scm.com/downloads), and
   [Node.js](https://nodejs.org/en/download) installers. The Node.js installer
   includes npm.
2. Install `uv` with the shell installer above, or with Homebrew:

   ```bash
   brew install uv
   ```
3. Install and launch [Docker Desktop for Mac](https://docs.docker.com/desktop/setup/install/mac-install/).
   Choose the installer for Apple silicon or Intel, matching your Mac.
4. Download and install the macOS app from
   [Ollama Downloads](https://ollama.com/download). Launch Ollama so its local
   API is running.

#### Windows

Use PowerShell for the commands in this guide. Install Python 3.12+, Git, and
Node.js 22.12+ or 24 LTS using the official [Python](https://www.python.org/downloads/),
[Git](https://git-scm.com/downloads), and [Node.js](https://nodejs.org/en/download)
Windows installers. The Node.js installer includes npm.

Install `uv` from PowerShell:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Alternatively, if `winget` is available:

```powershell
winget install --id astral-sh.uv -e
```

Install [Docker Desktop for Windows](https://docs.docker.com/desktop/setup/install/windows-install/),
enable its WSL 2 backend when prompted, then start Docker Desktop. Install
[Ollama for Windows](https://ollama.com/download), then launch Ollama. Keep the
backend running natively in PowerShell; it connects to Ollama and Docker through
`localhost`.

For ARM machines, use installers supporting your processor architecture. Ollama
model performance and GPU acceleration depend on the operating system and GPU.

## Ollama models and runtime mode

The app is configured for **local Ollama inference**, not a hosted/cloud model
API. The backend defaults are in `RAG-Python/app/core/config.py` and can be
overridden in `RAG-Python/.env`:

| Setting | Default | Used for |
| --- | --- | --- |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Local Ollama HTTP API |
| `OLLAMA_LLM_MODEL` | `gemma4:e2b` | Chat answers, listwise reranking, and history summaries |
| `OLLAMA_EMBEDDING_MODEL` | `nomic-embed-text` | Document and query embeddings (768 dimensions) |

Start Ollama, then download both models once:

```bash
ollama pull gemma4:e2b
ollama pull nomic-embed-text
ollama list
```

Ollama keeps the model files locally. Keep the Ollama application/service
running while using chat or ingesting documents. The model downloads are large;
allow several gigabytes of free disk space. If your machine cannot run the
default chat model comfortably, configure `OLLAMA_LLM_MODEL` to another
Ollama-compatible chat model and pull that exact model first. Choose one with
vision support to use image attachments. Keep the embedding model compatible
with the database's 768-dimensional vector column.

## Configure local environment files

From the repository root, copy the examples. The backend example already matches
the Compose database port and the Vite origin:

### Linux and macOS

```bash
cp RAG-Python/.env.example RAG-Python/.env
cp RAG-UI/.env.example RAG-UI/.env
```

### Windows PowerShell

```powershell
Copy-Item RAG-Python/.env.example RAG-Python/.env
Copy-Item RAG-UI/.env.example RAG-UI/.env
```

The defaults are for local development. Important settings:

- `DATABASE_URL` points to PostgreSQL on `localhost:5433`. `RAG-Python/compose.yaml`
  maps host port `5433` to the database container's port `5432`.
- `CORS_ORIGINS` includes `http://localhost:5173`, allowing the browser UI to
  call the backend directly.
- `OLLAMA_BASE_URL` and model names select the local Ollama service and models.
- `VITE_API_BASE_URL` points the UI at `http://localhost:8000`.

Do not commit `.env` files or put production secrets in these local examples.

## Start the whole application

Run these steps in order. Keep Ollama running in the background. Start the
database and API in one terminal, and the UI in another.

### 1. Start PostgreSQL with pgvector

From the repository root:

```bash
cd RAG-Python
docker compose up -d db
docker compose ps
```

Wait until the `db` service reports `healthy` before applying migrations. Its
health check uses `pg_isready`; first startup may take a little time while the
image downloads and initializes.

### 2. Install backend dependencies, migrate, and start the API

In the same `RAG-Python` terminal:

```bash
uv sync --locked
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Run these from inside `RAG-Python` so the backend loads `RAG-Python/.env`. Keep
this terminal open. The API should be available at:

- API docs: <http://localhost:8000/docs>
- Liveness: <http://localhost:8000/health/live>
- Database readiness: <http://localhost:8000/health/ready>

### 3. Install frontend dependencies and start the UI

Open a second terminal at the repository root.

#### Linux and macOS

```bash
cd RAG-UI
npm ci
npm run dev
```

#### Windows PowerShell

```powershell
Set-Location RAG-UI
npm ci
npm run dev
```

Open <http://localhost:5173>. The first `npm ci` installs the exact frontend
dependencies from `package-lock.json`; later starts only need `npm run dev`.

## Smoke test the local setup

Open the UI and add a short text document under **Documents**. Confirm that it
has a chunk count, then start a new chat and ask a question answered by that
document. A streamed answer checks both the embedding and chat models.
With a vision-capable model, try attaching an image in the chat composer.
The readiness probe checks PostgreSQL only.

## Stop and restart

- Stop the API and UI with `Ctrl+C` in their terminals.
- Stop PostgreSQL while preserving its data with `docker compose stop` from
  `RAG-Python` (or `docker compose down`, which removes the container but keeps
  the named data volume).
- Restart PostgreSQL with `docker compose up -d db`; restart the API and UI with
  the commands above.
- `docker compose down -v` deletes the database volume and all locally stored
  documents and chat history. Use it only when you intend to reset local data.

## Common checks and troubleshooting

| Symptom | Check |
| --- | --- |
| API cannot connect to PostgreSQL | `docker compose ps` should show the database as healthy. Confirm `DATABASE_URL` uses port `5433` and that no other process is occupying it. |
| API reports missing database tables or extension | Run `uv run alembic upgrade head` from `RAG-Python` after PostgreSQL is healthy. The provided `pgvector/pgvector:pg17` image supplies the vector extension. |
| Ollama connection refused | Start the Ollama app/service and check `http://localhost:11434`. Run `ollama list` and pull the exact model names in `.env`. |
| Model not found | Run `ollama pull gemma4:e2b` and `ollama pull nomic-embed-text`; ensure `.env` model names match. |
| Browser reports a CORS error | Ensure `RAG-Python/.env` has `CORS_ORIGINS=["http://localhost:5173"]`, then restart the API. |
| Frontend cannot reach API | Confirm the API is listening on port `8000` and `VITE_API_BASE_URL` is `http://localhost:8000`. |
| Port already in use | Stop the conflicting service or change the relevant port and update dependent URLs in both `.env` files. |

## Useful development commands

Backend commands (run inside `RAG-Python`):

```bash
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
uv run ty check
uv run alembic check
```

Frontend commands (run inside `RAG-UI`):

```bash
npm run lint
npm run build
```

The API tests use SQLite and do not require PostgreSQL or Ollama. Live document
ingestion and chat require the database, Ollama service, and both configured
models. Run the migration check against a migrated PostgreSQL database.

## Project guides and key files

- [Agent instructions and source map](AGENTS.md)
- [Backend guide](RAG-Python/README.md)
- [UI guide](RAG-UI/README.md)
- [Backend environment example](RAG-Python/.env.example)
- [UI environment example](RAG-UI/.env.example)
- [PostgreSQL Compose service](RAG-Python/compose.yaml)

## Official installation references

- [Ollama downloads and platform installers](https://ollama.com/download)
- [Ollama `gemma4` model](https://ollama.com/library/gemma4)
- [Ollama `nomic-embed-text` model](https://ollama.com/library/nomic-embed-text)
- [`uv` installation](https://docs.astral.sh/uv/getting-started/installation/)
- [Python downloads](https://www.python.org/downloads/)
- [Git downloads](https://git-scm.com/downloads)
- [Node.js downloads](https://nodejs.org/en/download)
- [Docker Compose installation](https://docs.docker.com/compose/install/)
- [Docker Desktop for macOS](https://docs.docker.com/desktop/setup/install/mac-install/)
- [Docker Desktop for Windows](https://docs.docker.com/desktop/setup/install/windows-install/)
- [Docker Engine for Linux](https://docs.docker.com/engine/install/)
