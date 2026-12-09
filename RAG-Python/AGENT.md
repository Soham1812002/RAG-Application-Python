# RAG application agent instructions

## Start here

1. Inspect the worktree and the files relevant to the request. Preserve existing user changes.
2. Use [the manifest](.agents/manifest.yaml) for the command registry, workflows, and approval gates. Read the applicable policies in `.agents/policies/`.
3. Use the smallest workflow that covers the work. For docs-only changes, use the [documentation maintenance skill](.agents/skills/documentation-maintenance/SKILL.md). For feature work, defects, or refactoring, use the matching workflow in `.agents/workflows/`. Apply role checklists sequentially when delegation is unavailable or outside the task scope.

## Find the source of truth

| Task | Start with |
| --- | --- |
| Local setup | [Repository README](../README.md), [backend environment example](.env.example), [Compose database](compose.yaml) |
| API contracts | [Backend guide](README.md), [routes](app/api/v1/routes/), [schemas](app/schemas/), [shared errors](app/core/errors.py) |
| Model and retrieval behavior | [RAG orchestration](app/services/rag.py), [retrieval SQL](app/repositories/chat.py), [settings](app/core/config.py) |
| Ingestion | [Extraction](app/services/extractor.py), [chunking](app/services/chunking.py), [ingestion service](app/services/ingestion.py) |
| Schema and migrations | [ORM models](app/models/), [Alembic revisions](alembic/versions/) |
| Browser behavior | [UI guide](../RAG-UI/README.md), [hooks](../RAG-UI/src/hooks/), [API clients](../RAG-UI/src/services/) |
| Verification | [Backend fixtures](tests/conftest.py), [backend tests](tests/), [golden-set evaluator](evals/run_eval.py), [UI scripts](../RAG-UI/package.json) |

Run backend and framework commands from `RAG-Python/`. Run npm commands from `RAG-UI/`. Treat code, schemas, migrations, and lockfiles as the evidence for current behavior. Use [the framework guide](.agents/README.md) when editing the framework itself.

## Approval and verification

Follow the manifest's approval gates for destructive actions, dependency changes, breaking API changes, production access, and commits or deployment. Use disposable local data for PostgreSQL and Ollama checks. Backend tests use SQLite and test doubles. PostgreSQL retrieval, real model output, and browser behavior need their own checks when affected.

Update the nearest guide in the same change as any setup, configuration, API, data, or user-visible behavior change. Keep the repository README focused on setup. Regenerate marked backend adapters after editing their sources and run the framework validator and export check. The root agent entry points are maintained directly.

## Completion and handoff

Report what changed, the affected files or guides, the verification commands and their results, and any known gaps or approvals still needed. Identify skipped checks and the reason. Keep secret values and private data out of summaries.
