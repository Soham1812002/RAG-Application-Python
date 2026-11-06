---
name: feature-development
description: End-to-end procedure for delivering a new capability with contract-first design, incremental implementation, tests and independent review.
version: 1.0.0
---

# Skill: Feature Development

## Purpose

Provide a repeatable path from an approved feature request to a verified,
documented change. This skill defines the sequence and evidence; the assigned
agents remain accountable for their own outputs.

## When to Use

Use when the request adds or extends observable behavior: a new endpoint, field,
workflow, integration, page or configuration option.

Do not use for:

- a defect with existing intended behavior → `bug-fixing`;
- a structural change with no behavior change → `refactoring`;
- a question or read-only inspection → answer directly;
- a one-file, non-sensitive change → orchestrator fast path (AGENT.md §5.4).

## Required Context

- Goal, non-goals and testable acceptance criteria.
- Repository state, stack, existing patterns and validation commands.
- The selected workflow and agent set from `.agents/manifest.yaml`.
- Relevant policies, especially coding standards, security and testing.
- Frozen API/data contract if one exists; otherwise the architect's design.
- Known constraints: compatibility, performance, dependencies, deadlines.

Missing context is resolved from the repository or recorded as an assumption
with its impact. Do not begin implementation on an unresolved contract.

## Procedure

1. **Confirm scope.** Restate the goal and acceptance criteria. Identify what is
   explicitly out of scope. If a wrong assumption would be expensive, ask one
   consolidated question.
2. **Inspect before designing.** Read the closest existing feature end to end:
   route → dependency → service → repository/model → schema → test. Note naming,
   error shape, pagination and auth patterns.
3. **Decide the minimum design.** Use the existing architecture. Involve
   `architect` only when the change adds a module, changes a public contract,
   spans layers, or has a real trade-off. Record the decision.
4. **Freeze interfaces.** Define routes, request/response models, status codes,
   error cases and data changes before parallel work. Contract changes precede
   consumers; migrations precede readers of new columns.
5. **Slice vertically.** Split into the smallest deliverable slices (e.g.
   schema + service + endpoint + tests). Each slice must leave the system
   runnable; do not build all layers for all endpoints before testing any.
6. **Implement in dependency order.** Data model → migration → service →
   endpoint → client/UI → docs. One writer per file; parallelize only disjoint
   slices against frozen interfaces.
7. **Test with the behavior.** Add a positive test, a validation/negative test,
   and an authorization test for each protected path. Keep tests deterministic
   and isolated.
8. **Validate progressively.** Run targeted tests after each slice, then lint,
   type check and the full suite before review. Re-run after every fix.
9. **Document the change.** Update OpenAPI descriptions, README/usage docs,
   `.env.example`, ADRs and changelog where behavior or configuration changed.
10. **Review independently.** Send the diff, acceptance criteria and evidence to
    `code-reviewer`; add `security-reviewer` for sensitive surfaces. Resolve
    blockers and re-validate.
11. **Summarize.** Report files, commands/results, contract changes, risks,
    follow-ups and required approvals. State partial work explicitly.

## Validation Requirements

- Every acceptance criterion maps to a test or a documented manual check.
- New behavior has success, validation-failure and authorization coverage.
- Contract changes are reflected in OpenAPI and covered by API assertions.
- Migrations upgrade and downgrade on a disposable database when applicable.
- Lint, format and type checks pass, or the skip and risk are reported.
- The full suite passes; pre-existing failures are identified as baseline.
- Review verdict is approve or approve-with-follow-ups before completion.
- No secrets, debug output, dead code or unrelated churn in the diff.

## Expected Results

- Working, minimal feature implementation that matches the frozen contract.
- Tests and validation evidence tied to acceptance criteria.
- Updated documentation and configuration examples.
- Review findings resolved or explicitly accepted by the user.
- A final summary with residual risk and follow-ups.

## If It Goes Wrong

- Contract conflict → stop, return to `architect`, re-freeze before coding.
- Missing dependency or credential → stop and request approval; do not work around
  security controls.
- Repeated validation failure (> 3 attempts) → escalate with evidence and options.
- Scope growth → split into a follow-up; do not silently expand the change.
