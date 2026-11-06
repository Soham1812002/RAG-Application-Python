---
name: refactoring
description: Behavior-preserving structural change in small reversible steps, guarded by characterization tests and reviewed for hidden contract effects.
version: 1.0.0
---

# Skill: Refactoring

## Purpose

Improve internal structure — readability, duplication, boundaries, naming,
testability — without changing observable behavior. Every step must be
independently verifiable and reversible.

## When to Use

Use when the goal is structural: extract a service, split a module, remove
duplication, rename internal symbols, simplify control flow, or reorganize tests.

Do not use for:

- new or changed behavior → `feature-development`;
- incorrect behavior → `bug-fixing`;
- dependency upgrades → treat as a separate, approved change;
- schema changes → `database-engineer` with the relevant workflow.

## Required Context

- The structural problem and why it costs now (not hypothetical future value).
- Behavior that must remain identical: API contract, status codes, error shapes,
  persisted data, logs/metrics that consumers rely on.
- Existing tests and coverage for the affected area.
- Call sites, public imports and external consumers.
- Performance constraints and hot paths.
- Validation commands that run quickly enough for stepwise checks.

## Procedure

1. **Define the invariant.** List observable behavior that must not change.
   Include public API, error semantics, database representation if it is part of
   the contract, and side effects.
2. **Establish a baseline.** Run the affected tests and record the result before
   editing. If coverage is weak, add characterization tests that lock current
   behavior — including quirks that are intentionally preserved.
3. **Choose the target structure.** Keep it the smallest improvement that solves
   the stated problem. Avoid a grand rewrite; avoid introducing a new pattern
   beside an existing one.
4. **Plan reversible steps.** Each step should be small enough to review and to
   revert independently: move → update imports → run tests, repeated. Keep the
   system runnable after every step.
5. **Refactor in dependency order.** Extract leaf modules before their callers;
   rename after usages are understood; delete dead code only after confirming no
   dynamic references.
6. **Preserve the contract.** Do not change route paths, payloads, status codes,
   error bodies, CLI flags or config keys. If a contract change is unavoidable,
   stop and escalate — that is a feature, not a refactor.
7. **Run tests after every step.** Targeted tests first, then the full suite at
   meaningful checkpoints. If a test fails, fix the step or revert it; do not
   adjust the test to match new behavior.
8. **Check hidden consumers.** Search for imports, string references, entry
   points, plugins, serialized names and documentation that depend on moved or
   renamed symbols.
9. **Check performance.** For hot paths, compare a simple benchmark or query
   count before/after. Refactoring must not introduce N+1 queries or extra I/O.
10. **Review the whole series.** Send the cumulative diff to `code-reviewer`,
    emphasizing behavior preservation. Keep mechanical moves separate from
    semantic edits where possible.
11. **Summarize.** State what changed structurally, what provably did not change,
    test evidence, and any follow-up refactors deliberately deferred.

## Validation Requirements

- Baseline and post-refactor test results are both captured.
- Characterization tests cover behavior that lacked coverage before.
- Public contracts (routes, schemas, errors, config, persistence) are unchanged,
  or the change was escalated and approved.
- All call sites and references are updated; no dead imports or orphan modules.
- Lint, format, type check and full suite pass.
- No behavior-changing edits are hidden inside mechanical moves.
- Performance-sensitive paths show no material regression.

## Expected Results

- Clearer structure with identical observable behavior.
- Characterization/regression tests protecting the refactor.
- A stepwise diff that is easy to review and revert.
- Evidence that contracts and performance were preserved.
- A list of deferred improvements and remaining risks.

## Stop Conditions

- A step requires a behavior or contract change → escalate to the appropriate
  workflow and require approval.
- Tests fail for reasons that cannot be explained by the move → revert the step
  and investigate before continuing.
- The refactor grows beyond the agreed scope → split it; do not continue a
  rewrite under a cleanup label.
- Coverage is too weak to detect regressions → add characterization tests first,
  or narrow the scope to what can be verified.
