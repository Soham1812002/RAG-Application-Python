---
name: documentation-maintenance
description: Audit and update setup, API, configuration, architecture, and agent documentation against the current repository.
version: 1.0.0
---

# Documentation Maintenance

## Purpose

Keep setup instructions and agent context accurate and easy to scan.

## When to Use

Use for docs audits, setup updates, and changes to project instructions. Use the
relevant implementation workflow as well when the request changes application behavior.

## Required Context

Read `AGENT.md`, `.agents/policies/documentation.md`, the affected guides, and
the code or configuration that defines the behavior being documented.

## Procedure

1. Map the affected setup steps, APIs, settings, data changes, or user flows to
   their owners. Read settings alongside the env examples, routes alongside
   schemas and clients, and migrations alongside ORM models.
2. Keep setup in the repository README, backend behavior in the backend guide,
   and browser behavior in the UI guide. Link to the relevant section or file.
3. Keep project validation commands and workflow triggers aligned with the
   package manifests. Edit canonical framework sources and export the adapters.
4. Record concrete limits from the implementation and call out checks that
   require PostgreSQL, Ollama, or a browser.

## Validation Requirements

Check local links, config names and defaults, route names, script names, and
command working directories. Run `git diff --check`. For framework changes run
the strict validator, regenerate adapters, and check their output from
`RAG-Python/`:

```bash
python3 .agents/tools/validate.py --strict
python3 .agents/tools/export.py --runtime all
python3 .agents/tools/export.py --runtime all --check
```

Choose runtime checks for changed behavior or executable instructions. Report any
checks that could not run and their prerequisites.

## Expected Results

One maintained location for each topic, working entry points, and a short
handoff that identifies the source and verification for the updated guidance.
