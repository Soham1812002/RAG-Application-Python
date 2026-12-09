# Testing Policy

**Applies to:** every agent and every change. Tests are the evidence that a
change works; a passing suite with weak assertions is not evidence.

## 1. Strategy

Use the lowest test level that proves the behavior:

- **Unit** — pure functions, validators, business rules, error mapping. Fast and
  numerous.
- **Integration** — services with a real database, transactions, constraints,
  repositories, migrations. Isolated per test.
- **API/contract** — routes, status codes, auth, response/error shapes,
  pagination and OpenAPI compatibility.
- **End-to-end** — only critical user journeys, run sparingly in CI.
- **Manual/browser** — visual and accessibility checks when automation is not
  practical; document what was checked.

Do not test the same behavior at every level. Cover the contract at the API
level and the logic at the unit level.

## 2. Layout

Follow the existing layout. For greenfield work:

```text
tests/
  conftest.py          # app, client, db, auth fixtures
  unit/
  integration/
  api/
  e2e/                 # optional
```

- Use names that describe behavior, such as `test_ingest_document_rejects_blank_title`.
- One behavior per test; one logical assertion group per test.
- Use markers for slow/integration/e2e; keep the default suite fast.

## 3. Required Coverage per Change

Every behavior change needs:

- a **positive** test for the intended outcome;
- a **negative** test for invalid input or the relevant failure mode;
- an **authorization** test for protected behavior (anonymous, wrong role,
  wrong tenant where applicable);
- a **regression** test for defects (fails before, passes after).

Contract changes also need status code, response shape and error shape
assertions. Migration changes need upgrade/downgrade verification on a disposable
database.

## 4. Fixtures and Isolation

- Reuse existing fixtures/factories. Do not build a parallel harness.
- Database: prefer per-test transaction rollback or a disposable schema/database.
  Never point tests at a shared or production database.
- Clear `app.dependency_overrides` and cached settings after each test.
- Generate unique values per test; never depend on seed-row IDs or insertion
  order.
- Reset time, randomness and environment variables explicitly.
- Close HTTP clients, sessions and background tasks.

Example pattern (adapt to the project):

```python
@pytest.fixture
def client(db_session):
    app.dependency_overrides[get_db] = lambda: db_session
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
```

## 5. Async Tests

- Use the project's plugin (`pytest-asyncio` or `anyio`) and its configured mode.
- Do not mix `TestClient` and async DB sessions in the same test without a clear
  boundary.
- Use `httpx.AsyncClient` with `ASGITransport` for async API tests.
- Avoid event-loop-scoped state that leaks between tests.

## 6. Mocking

- Mock only true boundaries: external HTTP, email, payments, clocks, object
  storage.
- Do not mock the service or repository under test; that removes the behavior
  being verified.
- Prefer fakes over deep mock chains. Assert that the boundary was called with
  the expected, validated payload.
- Never let a test hit a live third-party API.

## 7. Determinism and Flakes

- No arbitrary `sleep`. Use polling with a timeout or inject a clock.
- No dependence on test execution order or shared mutable state.
- A suspected flake must be reproduced with evidence: run it in isolation and in
  the full suite at least three times, then fix the cause.
- Do not add automatic retries, `xfail` or skips to hide flakiness.

## 8. Coverage

- Target ≥ 80% coverage of changed lines/modules; overall coverage must not
  decrease.
- Coverage is a diagnostic, not a goal. Assertion-free tests that inflate the
  number are a defect.
- Report changed-code coverage and the global delta. If coverage tooling is
  unavailable, state that and explain the manual evidence.

## 9. Security and Negative Testing

- Test authentication required vs optional on every route.
- Test object-level authorization (another user's/tenant's ID).
- Test mass-assignment attempts (role, owner, price, status fields).
- Test injection-shaped input, oversized payloads and invalid content types.
- Test that errors do not leak internals or confirm sensitive existence.
- Rate-limit and upload paths need at least a smoke test.

## 10. Performance

- Add a regression test or query-count assertion for hot paths when practical.
- Do not add timing assertions with tight thresholds to the default suite; they
  are flaky. Use benchmarks with generous budgets and mark them separately.

## 11. CI and Commands

Use the project's runner. Default commands (when tooling exists):

```bash
uv run pytest -q
uv run pytest -q --cov=app --cov-report=term-missing
uv run ruff check .
uv run ruff format --check .
uv run ty check
```

The default API suite uses in-memory SQLite. Verify PostgreSQL retrieval and migrations on a disposable PostgreSQL instance. Run `npm run lint` and `npm run build` from `RAG-UI/` for UI changes.

- Required checks must pass before review. Skips need a documented reason.
- Run targeted tests during development, the full suite before completion.
- Report exact commands and results; never claim a pass from memory.
- Pre-existing failures are identified as baseline, not fixed opportunistically.

## 12. Test Hygiene Checklist

- [ ] Tests fail for the intended reason when behavior is broken.
- [ ] Deterministic, isolated, order-independent.
- [ ] No live services, production data or shared databases.
- [ ] Positive, negative and authorization cases covered.
- [ ] Contract and error shapes asserted.
- [ ] Defect has a regression test that fails before the fix.
- [ ] No deleted/skipped/loosened tests to reach green.
- [ ] Coverage reported; skips and residual risk stated.
