# Documentation Policy

**Applies to:** every agent and every change. Documentation is part of the
deliverable, not an afterthought. Document behavior and decisions, not a
restatement of the code.

## 1. Principles

- Write for the next person who must run, debug or change this system.
- Document **why**, constraints, trade-offs and operational steps. The code
  already shows **what**.
- Keep docs close to the thing they describe and update them in the same change.
- Be concise: short paragraphs, examples, tables. No filler or duplicated prose.
- Never include secrets, real customer data or internal hostnames in docs.

## 2. What Must Be Documented

Update in the same change when affected:

- **Public API behavior** — routes, auth requirements, parameters, responses,
  errors, pagination, rate limits, examples.
- **Configuration** — every environment variable in `.env.example` with purpose,
  format, default and whether it is required/secret.
- **Data changes** — new tables/columns, constraints, retention, migration and
  rollback steps.
- **Operational behavior** — new jobs, queues, external dependencies, timeouts,
  retry policy, dashboards/alerts.
- **Architecture decisions** — ADRs for durable or surprising choices.
- **User-visible changes** — update the affected guide and any tracked changelog or release notes.
- **Known limitations** — constraints, deferred work, accepted risks.

## 3. README

The README is the entry point for a human. Keep it current:

- What the service does and who it is for.
- Prerequisites and exact setup commands.
- How to run locally, run tests, lint and type-check.
- Environment variables (point to `.env.example`).
- Database migration commands and test-database setup.
- API documentation location and authentication model.
- Common troubleshooting and where to get help.

Do not paste the entire framework documentation into the README; link to
`.agents/README.md` for agent behavior.

## 4. API Documentation

- Give every route a summary and description that explains behavior, not just
  the HTTP verb.
- Document auth requirements, scopes/roles, idempotency and side effects.
- Document error responses and the shared error envelope.
- Use realistic request/response examples with non-sensitive values.
- Mark deprecated fields and the migration path.
- Keep OpenAPI accurate; a contract change without an OpenAPI update is
  incomplete.
- Do not expose internal-only routes or debug endpoints in public docs.

## 5. Docstrings and Comments

- Docstrings on public modules, classes and functions: purpose, parameters,
  returns, raised exceptions when non-obvious.
- Prefer a one-line summary; add detail only when it prevents misuse.
- Comments explain rationale, invariants, workarounds and non-obvious
  constraints. Never narrate the next line.
- Delete commented-out code; git history preserves it.
- Keep type hints as the primary parameter documentation; do not duplicate them
  in prose unless semantics need explanation.
- Mark `TODO`/`FIXME` with an owner and a tracking reference.

## 6. Architecture Decision Records

Create `docs/adr/NNNN-<kebab-title>.md` for decisions that are durable, costly to
reverse, or likely to be questioned later:

```markdown
# NNNN. <Decision title>

- Status: proposed | accepted | superseded by NNNN
- Date: YYYY-MM-DD
- Owners: <agent/role>

## Context
<forces, constraints, current state>

## Decision
<what we will do>

## Alternatives considered
<option — pros — cons — why rejected>

## Consequences
<positive, negative, follow-ups, migration/rollback>
```

Do not write an ADR for routine implementation details.

## 7. Changelog and Release Notes

- Use the project's existing changelog format when a changelog is tracked.
- Group by Added / Changed / Fixed / Deprecated / Removed / Security.
- Describe user-visible impact, not internal refactors.
- Call out breaking changes, migrations and required operator actions.
- Do not claim a release that was not validated or approved.

## 8. Runbooks and Operations

When a change adds operational behavior, document:

- how to detect failure (logs, metrics, alerts);
- how to retry/recover safely and whether the operation is idempotent;
- rollback steps, including data implications;
- required approvals and who to contact;
- known failure modes and their symptoms.

## 9. Agent Handoff Summaries

Use the [completion guidance](../../AGENT.md#completion-and-handoff) when
reporting files, validation results, contract changes, and outstanding work.

- distinguish verified from assumed;
- report skipped checks and residual risk;
- do not claim tests or reviews that did not run;
- do not include secrets or sensitive values.

## 10. Documentation Quality Checklist

- [ ] README/setup commands still work.
- [ ] New/changed API is reflected in OpenAPI with examples.
- [ ] New env vars are documented in `.env.example`.
- [ ] Migration/rollback steps are documented.
- [ ] Durable decisions have an ADR.
- [ ] User-visible changes are documented in the relevant guide and any tracked changelog.
- [ ] Docs contain no secrets, PII or stale instructions.
- [ ] Links and file paths resolve.
