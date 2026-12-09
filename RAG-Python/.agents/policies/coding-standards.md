# Coding Standards

**Applies to:** every agent and every change.
**Precedence:** existing project conventions → this policy → framework defaults.
If the repository contradicts this policy, follow the repository and note the
discrepancy; do not silently reformat or "fix" unrelated code.

## 1. Runtime Baseline

- Follow `requires-python` from `pyproject.toml`. If absent, target Python 3.11+
  for greenfield work and avoid syntax newer than the declared target.
- Prefer the project's package manager (`uv` if a `uv.lock` exists, otherwise
  pip/poetry as configured). Never install globally.
- Keep the lockfile consistent with dependency changes. Dependency changes need
  approval (see §13).
- Do not commit virtualenvs, caches, coverage artifacts or `.env` files.

## 2. Recommended FastAPI Layout

Adopt the existing layout when one exists. For greenfield work, use:

```text
app/
  main.py                 # app factory, middleware, router registration
  api/
    deps.py               # shared dependencies (db, auth, pagination)
    v1/
      router.py           # aggregates domain routers under /api/v1
      routes/<domain>.py  # thin HTTP adapters
  core/
    config.py             # pydantic-settings, env validation
    security.py           # auth primitives, hashing, token handling
    logging.py            # structured logging setup
  db/
    base.py               # declarative base, naming conventions
    session.py            # engine + session dependency
  models/                 # SQLAlchemy models
  schemas/                # Pydantic request/response models
  services/               # business logic, framework-agnostic
  repositories/           # query/persistence access
tests/
  unit/ integration/ api/ conftest.py
alembic/                  # migrations
```

Rules:

- Routers parse, validate, authorize and delegate. No business logic or SQL.
- Services hold business rules and must not import FastAPI request/response
  objects. Raise domain exceptions; the API layer maps them.
- Repositories own queries. No HTTP concepts, no response shaping.
- Schemas are separate from ORM models. Never expose ORM models directly.
- Shared dependencies live in `api/deps.py` or the existing equivalent.
- One router module per domain; register it in the version router, not in
  `main.py` ad hoc.

## 3. Style and Tooling

- Formatter: `ruff format` (or the project's formatter). 100-character lines,
  4-space indentation, double quotes.
- Linter: `ruff check` with the project configuration. Do not disable rules
  inline without a comment explaining why.
- Imports: standard library → third party → local, separated by blank lines.
  Prefer absolute imports within the app.
- No unused code, commented-out blocks, debug prints or `TODO` without an owner.
- Functions should do one thing; keep them under ~50 lines and cyclomatic
  complexity under ~10. Extract when the limit is exceeded for a real reason.
- No mutable default arguments. No bare `except:`. Catch the narrowest type.
- Use `pathlib` over string path manipulation.
- Use f-strings for formatting; use the logging module, not `print`, in app code.

## 4. Typing

- Type all public functions, methods and module-level constants.
- Use `T | None` only when the target Python supports it; otherwise `Optional[T]`.
- Avoid `Any`; when unavoidable, isolate it at a boundary and validate the value.
- Prefer precise container types (`Sequence`, `Mapping`) for inputs.
- Pydantic models are the source of truth for external data shapes.
- Run `uv run ty check` for backend type checking. Justify any type ignores.

## 5. Naming

- `snake_case` functions/variables, `PascalCase` classes, `UPPER_SNAKE` constants.
- Modules: short, lowercase, no plurals unless domain-appropriate.
- Booleans read as predicates (`is_active`, `has_access`).
- Route functions describe the action (`list_documents`, `ingest_document`), not the
  HTTP verb alone.
- Database constraints/indexes follow the project's naming convention; keep it
  consistent across migrations.
- No abbreviations that are not already established in the domain.

## 6. API Conventions

- Version public APIs (`/api/v1`) unless the project uses another scheme.
- Every route declares a response model and accurate status codes.
- Success: `200` read/update, `201` create with `Location` when useful, `204`
  delete/no body. Errors: `400` malformed, `401` unauthenticated, `403`
  unauthorized, `404` absent, `409` conflict, `422` validation, `429` rate
  limited, `500` unexpected.
- Never return `200` with an error payload.
- Use plural resource nouns and predictable nesting. Avoid verbs in paths unless
  the action is genuinely not CRUD.
- List endpoints paginate with a bounded page size and a stable sort. Document
  the shape (`items`, `total`, `next_cursor` or equivalent).
- Use idempotency keys or natural unique constraints for retryable creates.
- Breaking changes require versioning or a compatibility window and approval.
- Document auth requirements in the route signature/dependencies and OpenAPI.
- CORS uses an explicit allow-list; never `*` with credentials.
- Do not expose interactive docs in production without an explicit decision.

## 7. Pydantic and Serialization

- Separate `Create`, `Update` and `Read` schemas when their rules differ.
- Use field validators for format/range invariants; use the database for
  uniqueness and referential integrity.
- Reject unknown fields on writes when the API contract is strict.
- Never serialize secrets, password hashes, internal flags or tenant IDs the
  caller must not see.
- Use `from_attributes` (or explicit mapping) for ORM-to-schema conversion.
- Keep defaults explicit; do not rely on mutable defaults.

## 8. Async and Concurrency

- Never call blocking I/O (`requests`, sync DB driver, `time.sleep`, heavy CPU)
  inside an `async def` path. Use an async client/driver or offload correctly.
- External calls need explicit timeouts and a bounded retry policy with backoff.
- Do not share mutable global state across requests. Use dependencies or
  request-scoped objects.
- Protect shared resources with the project's locking/transaction strategy; do
  not add ad-hoc locks without understanding the deployment model.
- Background tasks must not depend on request-scoped sessions that close early.
- Prefer `asyncio.TaskGroup` only when the target Python supports it.

## 9. Persistence

- Use SQLAlchemy 2.x style within the existing project; do not mix ORM styles.
- Queries belong in repositories/services, not routers or templates.
- Avoid N+1: use explicit eager loading where relationships are serialized.
- Add indexes for real filters/sorts/joins; justify each in the change.
- Transactions are explicit and scoped to one unit of work.
- No raw SQL string interpolation; use bound parameters.
- Migrations: see `.agents/policies/security.md` and the database agent rules.

## 10. Errors and Logging

Follow `.agents/policies/error-handling.md`. In short:

- Raise domain exceptions from services; map them centrally to HTTP responses.
- Never leak stack traces, SQL, file paths or secrets to clients.
- Log with structured context (request id, route, error code), never PII.
- Do not log and re-raise the same exception at every layer.

## 11. Security

Follow `.agents/policies/security.md`. In short: validate input at the boundary,
authorize at the object level, never hardcode secrets, escape output, use
parameterized queries, and keep auth/error paths free of information leaks.

## 12. Tests and Documentation

- Tests follow `.agents/policies/testing.md`; docs follow
  `.agents/policies/documentation.md`.
- New behavior without a test or a documented manual check is incomplete.
- Public API, configuration and operational behavior changes update docs in the
  same change.

## 13. Dependency Policy

- Prefer the standard library, then existing dependencies, then a new dependency.
- A new dependency requires: a concrete need, a maintained release, a compatible
  license, no known critical vulnerability, and user approval.
- Pin versions through the project lockfile; do not hand-edit lockfiles.
- Remove unused dependencies only when verified and approved.
- Never add a package solely for a one-line helper.

## 14. Git Hygiene

- Commit only when asked. Keep commits focused, conventional and free of
  generated noise. See `.agents/policies/git-conventions.md`.
- Never commit secrets, `.env` files, databases, coverage output or editor state.
- Do not mix formatting-only changes with behavior changes when avoidable.

## 15. Definition of Done

- [ ] Behavior matches acceptance criteria and follows this layout/style.
- [ ] Types are complete; lint/format/type checks pass or skips are reported.
- [ ] Tests cover success, failure and authorization paths.
- [ ] Errors and logs follow policy; no sensitive data exposed.
- [ ] Docs/OpenAPI/config examples updated.
- [ ] Diff is minimal, reviewed, and free of secrets/debug artifacts.
