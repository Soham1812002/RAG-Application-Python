---
name: bug-fixing
description: Reproduce, isolate, root-cause, minimally fix and regression-test a defect without masking it or weakening the suite.
version: 1.0.0
---

# Skill: Bug Fixing

## Purpose

Provide a disciplined defect workflow that proves the bug exists, finds its
cause, fixes that cause, and prevents recurrence. A fix that only hides the
symptom is not complete.

## When to Use

Use when observed behavior differs from intended behavior: failing tests, error
responses, stack traces, regressions, data inconsistencies, UI breakage.

Do not use for:

- a missing capability → `feature-development`;
- behavior-preserving cleanup → `refactoring`;
- an environment/tooling problem with no code defect → diagnose and report, no
  code change;
- an unreproducible report with no evidence → gather specifics first.

## Required Context

- Expected vs actual behavior, with exact request/input and environment.
- Full error output, logs, correlation IDs and timestamps.
- Reproduction steps and frequency (always/intermittent).
- Recent changes: `git log`, `git diff`, dependency updates, migrations.
- Affected layer: routing, validation, service, persistence, client, infra.
- Existing tests around the area and the commands to run them.

## Procedure

1. **Reproduce.** Create the smallest reliable reproduction. If it cannot be
   reproduced, document attempts and request the missing evidence (payload,
   version, logs, tenant/user context). Do not "fix" by guesswork.
2. **Contain if urgent.** If the defect is causing damage (data corruption,
   security exposure), propose a safe stopgap and require approval; do not let
   containment hide the root cause.
3. **Localize.** Determine which layer fails using evidence: request/response,
   validation errors, SQL/query output, logs, stack trace. Use `git bisect` only
   when history is available and the regression range is unknown.
4. **State the root cause.** Write one sentence: "X happens because Y, triggered
   by Z." If you cannot, keep investigating; a change without a cause is a guess.
5. **Write a failing test.** It must fail for the reported reason and pass after
   the fix. For intermittent defects, make the trigger deterministic or add the
   best available assertion and document the residual risk.
6. **Fix minimally.** Change the cause, not the symptom. Do not refactor adjacent
   code, reformat files or change unrelated behavior. If the root cause is
   architectural, escalate to `architect` instead of patching around it.
7. **Check the blast radius.** Search for the same pattern elsewhere, check
   callers and contract consumers, and verify data already affected by the bug
   (without mutating it).
8. **Add regression protection.** Keep the failing test; add boundary and
   authorization cases if the defect involved them.
9. **Validate.** Run the regression test, the affected module, then the full
   suite, lint and type checks. Compare against the pre-fix baseline.
10. **Review.** Send the diff, root cause, failing-then-passing evidence and
    any data-impact note to `code-reviewer`; involve `security-reviewer` if the
    defect exposed data or bypassed access control.
11. **Document.** Add a changelog entry or issue note with cause, fix, affected
    versions and any manual remediation required.

## Validation Requirements

- A reproduction existed and failed before the fix (evidence captured).
- The regression test fails without the fix and passes with it.
- No test was deleted, skipped, loosened or made order-dependent to get green.
- Related suites and the full suite pass; baseline failures are labeled.
- Lint and type checks pass, or skips are reported with risk.
- If data was corrupted, the remediation is documented and requires approval
  before execution.
- Security-related defects have a security review verdict.

## Expected Results

- Root cause statement backed by evidence.
- Minimal fix addressing the cause.
- Permanent regression test.
- Validation output and review verdict.
- Data-impact/rollback notes and a concise final summary.

## If It Goes Wrong

- Cannot reproduce → request precise evidence; do not ship a speculative change.
- Fix requires a contract or schema change → switch to the relevant workflow with
  the minimum extra agents, and require approval.
- Fix causes other failures → reassess the root cause; do not suppress them.
- Three failed attempts → escalate with the evidence, hypotheses and options.
