---
name: testing
description: Test strategy and execution for FastAPI projects, including fixtures, database isolation, async tests, coverage and failure triage.
version: 1.0.0
---

# Skill: Testing

## Purpose

Define how to produce trustworthy evidence for a change: the right test level,
isolated fixtures, meaningful assertions and reproducible results. This skill
describes the procedure; the `tester` agent owns verification.

## When to Use

Use when writing or repairing tests, reproducing a defect, validating a feature,
or deciding whether existing coverage is sufficient. Load it during
implementation and verification phases, not for unrelated documentation work.

## Required Context

- Acceptance criteria and the behavior/failure modes to prove.
- Existing test layout, fixtures, markers, plugins and CI command.
- Dependency versions for FastAPI, Pydantic, SQLAlchemy, pytest and async plugins.
- Database setup and isolation strategy (SQLite, Postgres, transactions).
- Auth mechanism and how tests obtain an authenticated client.
- Coverage configuration and thresholds.

## Procedure

1. **Build the matrix.** Rows = acceptance criteria and failure modes; columns =
   test level. Cover success, validation error, unauthenticated, unauthorized,
   not-found, conflict and upstream failure where relevant.
2. **Pick the lowest effective level.** Pure unit for logic; integration for
   persistence/transactions; API tests for contract, status codes and auth.
   Avoid duplicating the same assertion at three levels.
3. **Reuse the harness.** Use existing fixtures, factories and markers. Do not
   introduce a second test framework or a parallel fixture system.
4. **Isolate state.** Roll back transactions or use a disposable schema per
   test. Reset caches, dependency overrides and environment variables. Never
   share a database with other runs.
5. **Control nondeterminism.** Freeze time, seed randomness, use unique keys per
   test, mock external HTTP at the boundary, and avoid sleeps. Assert on
   outcomes, not timing.
6. **Write focused tests.** One behavior per test, descriptive name,
   arrange–act–assert, specific assertions. Prefer explicit values over snapshots
   for API contracts.
7. **Test the contract.** For new/changed endpoints assert method/path, status,
   response shape, error shape, pagination and auth behavior. Keep a contract
   test that would catch an accidental field rename.
8. **Test authorization.** Attempt access as anonymous, wrong-role and
   wrong-tenant users. A 200 for the happy path is not authorization coverage.
9. **Run targeted first.** `pytest -q <paths>` during development, then the full
   suite. Capture counts and failure excerpts. Re-run after every fix.
10. **Triage failures.** Classify product bug, test bug, environment issue or
    flake. For suspected flakes, run in isolation and in the full suite at least
    three times; report evidence, never mask with retries.
11. **Measure the right coverage.** Report changed-line/module coverage and
    global delta. Do not chase a percentage with assertion-free tests.
12. **Report.** Provide the matrix, commands, results, coverage and residual
    risk. Route defects to the owning agent with a minimal reproduction.

## Validation Requirements

- Every acceptance criterion has a test or a documented manual check.
- New behavior includes negative and authorization cases.
- Tests are order-independent, deterministic and isolated.
- No live external services, production data or shared databases.
- The suite fails for the intended reason when the behavior is broken.
- Full suite passes; baseline failures are labeled as pre-existing.
- Skips and xfails are justified and approved, not used to reach green.
- Exact commands and outputs are captured for the report.

## Expected Results

- A traceable test matrix with pass/fail evidence.
- New/updated tests in the project's established layout.
- Coverage delta and residual-risk notes.
- Defect reports with minimal reproduction and suspected layer.
- No weakening of the existing suite.

## FastAPI Notes

- Use `TestClient` for sync tests and `httpx.AsyncClient` with `ASGITransport`
  for async paths; do not mix event loops carelessly.
- Override dependencies via `app.dependency_overrides` and clear them afterwards.
- Assert validation errors against the project's actual error format (FastAPI's
  default 422 or the custom handler), not an assumed one.
- For database tests, verify constraint violations and rollback behavior, not
  just successful reads.
