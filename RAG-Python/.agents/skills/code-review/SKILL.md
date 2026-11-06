---
name: code-review
description: Evidence-based review procedure covering correctness, readability, architecture, security and performance, with severity and verdict rules.
version: 1.0.0
---

# Skill: Code Review

## Purpose

Produce a trustworthy, actionable review of a change: what is wrong, how it can
fail, and what to do about it. The review must be independent of the author and
grounded in the code and acceptance criteria.

## When to Use

Use before merging any non-trivial change, after a bug fix, after refactoring,
or when the user asks for a review. Skip for trivial documentation edits and
generated files, unless they affect behavior or security.

## Required Context

- Diff with base revision and full changed-file list.
- Requirement, acceptance criteria and implementation plan.
- Relevant contracts, schemas, call sites and tests.
- Validation commands and their output.
- Policies and project conventions.
- Prior findings when re-reviewing.

If the diff or intent is missing, request it. Reviewing without intent produces
style commentary instead of defect detection.

## Procedure

1. **Understand intent first.** Read the requirement and plan. Write down the
   expected behavior and the top three ways this change could break it.
2. **Read the diff twice.** First for shape and scope; second line by line with
   the surrounding code open. Check for unrelated changes.
3. **Correctness pass.** Trace every changed path. Check null/empty/boundary
   cases, status codes, error mapping, timezone/encoding, transaction scope,
   idempotency, retries and concurrency. Look for silent exception swallowing.
4. **Architecture pass.** Verify layering and dependency direction, contract
   fidelity, duplication, naming, and whether the change is in the right module.
   Flag design debt only when it has a concrete cost now.
5. **Security pass.** Check object-level authorization, tenant isolation, input
   validation, injection sinks, secrets, unsafe output, mass assignment and
   error/log leakage. Escalate complex surfaces to `security-reviewer`.
6. **Performance pass.** Check N+1 queries, unbounded collections, blocking I/O
   in async paths, repeated serialization, missing indexes and hot loops.
7. **Tests pass.** Confirm tests fail without the change, cover negative and
   authorization cases, and are deterministic. A green suite with weak
   assertions is a finding.
8. **Readability pass.** Naming, control flow, comments explaining *why*, dead
   code, consistency with nearby code. Do not enforce personal preference.
9. **Verify findings.** Re-read the line and construct the failure scenario. If
   you cannot justify it from the code, drop it or label it a question.
10. **Issue verdict.** Approve, approve-with-follow-ups, or request changes.
    Route findings to the owner; on re-review, check prior blockers first.

## Severity and Verdict

| Severity | Meaning | Blocks? |
| --- | --- | --- |
| blocker | Data loss, security exposure, broken contract, guaranteed failure | Yes |
| major | Likely defect, missing required validation/coverage, real regression risk | Yes |
| minor | Maintainability cost with a concrete fix | No, unless cheap |
| nit | Optional polish or preference | No |

Verdict rules:

- **approve** — no blocker/major; minors may be follow-ups.
- **approve-with-follow-ups** — no blocker/major; minor items tracked.
- **request-changes** — at least one blocker/major, or acceptance criteria
  unverifiable.

## Validation Requirements

- Every finding includes `file:line`, impact, concrete fix and evidence.
- Acceptance criteria are marked met, not met or unverifiable.
- Security findings are routed to `security-reviewer` when deep analysis is
  needed; do not guess at exploitability.
- Test assessment states what the tests would catch, not just that they pass.
- Findings are capped and prioritized; themes are summarized if numerous.
- No secrets are reproduced in the report.

## Expected Results

- Prioritized findings with a clear verdict.
- Explicit acceptance-criteria status.
- Test-quality assessment and missing negative cases.
- Non-blocking follow-ups separated from required fixes.
- Re-review confirms prior blockers are resolved and introduces no new risk.

## Anti-Patterns

- Reviewing hunks without surrounding context.
- Blocking on formatting not covered by policy.
- Restating the diff instead of judging it.
- Trusting the author's "tests pass" claim without evidence.
- Reporting speculative issues that cannot occur on a reachable path.
