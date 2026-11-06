# Universal AI Agent Development Framework

A vendor-independent development framework for this Python/FastAPI repository.
Canonical instructions live in `.agents/`; runtime-specific entrypoints and agent
wrappers are generated from them. A user describes a task, and the orchestrator
selects the workflow, agents and skills, then implements and verifies the change.

## 1. Design Principles

- **One source of truth.** `.agents/` is canonical. `CLAUDE.md`, `AGENTS.md`,
  `.claude/` and `.opencode/` are generated adapters.
- **Minimal delegation.** Simple tasks are handled directly or by one implementer
  plus one reviewer. Full workflows are reserved for multi-layer or risky work.
- **Separation of duties.** Authors do not approve their own changes; reviewers
  are read-only; security review is independent.
- **Evidence over claims.** Tests, linters and reviews must actually run, and
  skips must be reported with residual risk.
- **Contract first.** Interfaces, data changes and auth rules are frozen before
  parallel implementation.
- **Human approval at risk boundaries.** Destructive commands, dependencies,
  breaking contracts, data remediation and commits/deploys require explicit
  approval.

## 2. Directory Map

```text
AGENT.md                       # canonical orchestrator instructions
AGENTS.md                      # generated entrypoint (Codex/OpenCode/Antigravity)
CLAUDE.md                      # generated entrypoint (Claude Code, when exported)
.agents/
├── manifest.yaml              # registry, project profile, commands, approval gates
├── README.md                  # this document
├── agents/<id>/AGENT.md       # eight specialized agents
├── skills/<id>/SKILL.md       # five reusable procedures
├── workflows/*.yaml           # three machine-readable workflow DAGs
├── policies/*.md              # binding engineering standards
├── hooks/                     # hook intents + runtime fallbacks
├── runtimes/*.yaml            # per-runtime capabilities and adapters
├── tools/validate.py          # structure, reference and DAG validation
└── tools/export.py            # generates runtime adapters
```

Agent definitions contain role, responsibilities, capabilities, inputs, outputs,
execution process, restrictions, quality standards, completion criteria and
handoff. Skills contain purpose, trigger, required context, procedure, validation
and expected results. Skills are procedures; agents are accountable owners.

## 3. Request Lifecycle

```text
Request
  → classify (question / inspection / feature / defect / refactor / review / ops)
  → inspect repository + policies + manifest
  → select workflow from trigger rules (or fast path)
  → select required/optional agents and 1–2 skills
  → plan (goal, acceptance criteria, task DAG, risks, approvals)
  → delegate with self-contained briefs (parallel only on disjoint files)
  → implement (contract first, data before readers)
  → validate (targeted tests → lint/type → full suite → migration/contract)
  → independent review (+ security review when sensitive)
  → fix blockers → re-validate
  → summary with evidence, risks and approvals
```

### Workflow selection

| Request | Workflow | Typical agents |
| --- | --- | --- |
| New capability | `feature-development` | planner, architect, backend, tester, reviewer (+ frontend/db/security) |
| Broken behavior | `bug-fixing` | planner, tester, one domain owner, reviewer (+ security/db) |
| Structure only, same behavior | `refactoring` | planner, architect, tester, one domain owner, reviewer |
| Review only | `code-review` skill | code-reviewer (+ security-reviewer) |
| Question / inspection | none | orchestrator only |

Overlap is resolved by the dominant class. Do not run two full workflows for one
request.

### Agent roster

| Agent | Owns | Writes? |
| --- | --- | --- |
| `planner` | scoping, triage, task graph, delegation | no |
| `architect` | contracts, boundaries, data design, ADRs | docs only |
| `frontend-developer` | templates/HTMX/SPA integration | yes |
| `backend-developer` | FastAPI routes, schemas, services, DI | yes |
| `database-engineer` | models, constraints, queries, migrations | yes |
| `tester` | test matrix, tests, execution evidence | tests |
| `code-reviewer` | five-axis review, verdict | no |
| `security-reviewer` | threat model, security verdict | no |

Pseudo-agents used only in workflow YAML: `orchestrator` (the primary agent) and
`owning-agent` (whichever specialist owns the finding or fix).

### Skill loading

| Phase | Skill |
| --- | --- |
| New capability | `feature-development` |
| Defect | `bug-fixing` |
| Structural change | `refactoring` |
| Test work | `testing` |
| Review | `code-review` |

Load at most two at once. OpenCode discovers `.agents/skills` natively; other
runtimes read `SKILL.md` explicitly.

## 4. Fast Path (avoid over-delegation)

No subagents when all are true: one or two files, one layer, no contract/schema
or security change, under five lines of explanation, targeted validation.

One implementer + one reviewer for changes up to ~100 lines. Escalate to a full
workflow for multi-layer work, migrations, auth, or > ~300 changed lines.

## 5. Runtime Compatibility

| Capability | Claude Code | OpenAI Codex | OpenCode V2 | Google Antigravity |
| --- | --- | --- | --- | --- |
| Entrypoint | `CLAUDE.md` | `AGENTS.md` | `AGENTS.md` | `AGENTS.md` (unverified) |
| Subagents | native, generated | not assumed → sequential roles | native, generated | not assumed → sequential roles |
| Skills | `.claude/skills` symlinks | read `SKILL.md` manually | native `.agents/skills` | read manually |
| Hooks | partial (`settings.json`, manual) | none | partial (plugins) | none verified |
| Workflows | orchestrator executes YAML | orchestrator executes YAML | orchestrator executes YAML | orchestrator executes YAML |
| Permissions | per-subagent tools | sandbox modes | per-agent rules | product sandbox |

Important limitations:

- **No runtime provides a workflow engine.** The YAML DAG, parallelism and gates
  are enforced by the orchestrator, not by the platform.
- **Hook enforcement is not guaranteed.** Claude and OpenCode can implement some
  hooks; Codex and Antigravity rely on instruction-level guardrails and the
  runtime sandbox.
- **Read-only roles are advisory where the runtime lacks per-agent permissions.**
- **Antigravity support is unverified.** Only the shared entrypoint is generated;
  confirm its customization model before adding vendor files.
- **Fresh-context subagents** require self-contained briefs.

Full capability matrices, verification steps and fallbacks:
`.agents/runtimes/claude.yaml`, `codex.yaml`, `opencode.yaml`, `antigravity.yaml`.

### Generating adapters

```bash
python3 .agents/tools/export.py --runtime opencode   # AGENTS.md + .opencode/agents
python3 .agents/tools/export.py --runtime claude     # CLAUDE.md + .claude/agents + skills
python3 .agents/tools/export.py --runtime all        # all supported adapters
python3 .agents/tools/export.py --runtime all --check
python3 .agents/tools/export.py --runtime all --dry-run
```

The exporter refuses to overwrite files it did not generate unless `--force` is
given after review. Every generated file carries a marker; never hand-edit one.
Edit `.agents/` and re-export.

## 6. Project Profile and FastAPI Assumptions

The repository now contains a scaffolded FastAPI task CRUD service. The
authoritative profile, versions and commands live in `.agents/manifest.yaml`;
agents must still verify the installed stack at runtime.

- Runtime stack: Python 3.12 via uv, FastAPI, Pydantic v2 and
  pydantic-settings, SQLAlchemy 2 async, psycopg 3, Alembic, uvicorn.
- Test stack: pytest, pytest-asyncio, pytest-cov, HTTPX, aiosqlite,
  Ruff and mypy (strict).
- Production/local database is PostgreSQL; tests run against in-memory SQLite.
- Run `uv sync` before validation and use the manifest commands (`uv run ...`).
  Report missing tooling instead of claiming a step passed.
- Migrations are explicit and must be reviewed for reversibility. Commits,
  pushes, deployments and destructive migrations require explicit approval.
- The recommended layout and conventions are in
  `.agents/policies/coding-standards.md`.

## 7. Workflow Schema

Each workflow YAML contains:

- `trigger` — intents, keywords, examples, exclusions, priority.
- `scope` — small/medium/large definitions.
- `agents` — required, optional, required_one_of, conditional triggers, skip rules.
- `execution` — `stage_order`, `stages` (agent, `depends_on`, `tasks`,
  `parallel_with`, gates), task-level dependencies and `parallel_groups`.
- `validation` — ordered commands with required/when/fallback/on_failure.
- `approvals` — gate ID, stage, blocking flag, `required_when`, fallback.
- `outputs`, `stop_conditions`, `references`.

Task and stage IDs must be unique within a workflow. Dependencies must be acyclic
and point to earlier stages. Conditional stages are skipped when their `when`
rule does not apply; dependants continue. A dependency on a skipped optional
stage or task is treated as satisfied — the orchestrator records the skip and
does not invent work to fill it.

## 8. Hooks and Guardrails

`.agents/hooks/hooks.yaml` defines lifecycle intents: session start, pre-tool-use
guards, post-edit formatting/linting, pre-commit validation and completion gates.
No hooks are installed automatically. See `.agents/hooks/README.md` for event
mapping and the manual fallback checklist.

## 9. Approval Model

Explicit user approval is required for:

- destructive shell commands and history rewrites;
- destructive/irreversible migrations, backfills and data remediation;
- new or upgraded dependencies;
- breaking API/schema contract changes;
- reading secrets or accessing production systems;
- commits, pushes, tags, merges and deployments;
- disabling any security control.

Approval is requested with the exact command/target, impact, backup and rollback
plan. A prior general "go ahead" does not authorize a newly discovered destructive
step.

## 10. Extending the Framework

### Add an agent

1. Create `.agents/agents/<id>/AGENT.md` using the ten-section structure.
2. Add a manifest entry with description, path, workflows, skills and handoffs.
3. Reference it from the relevant workflow(s) and skill `used_by` lists.
4. Run validation, then re-export adapters.
5. Keep it independent and reusable; do not duplicate another agent's role.

### Add a skill

1. Create `.agents/skills/<id>/SKILL.md` with the six-section structure.
2. Add it to the manifest with `used_by` and workflows.
3. Reference it from workflows/skills where needed.
4. It must describe a procedure, not restate agent instructions.

### Add or change a workflow

1. Copy an existing workflow and update trigger/exclusions to avoid overlap.
2. Keep stages and tasks dependency-valid and tests before review.
3. Add validation commands that exist (with fallbacks) and explicit gates.
4. Update the manifest entry and cross-references.
5. Run validation and review the rendered DAG.

### Change a policy

Policies are binding for all agents. Update every affected agent/workflow
reference, keep the rule actionable and testable, and record the rationale.

## 11. Validation

```bash
python3 .agents/tools/validate.py          # errors only
python3 .agents/tools/validate.py --strict # warnings also fail
python3 .agents/tools/export.py --runtime all --check
```

Checks: required paths, YAML syntax, frontmatter, required agent/skill sections,
registry completeness, agent/skill/workflow/policy references, stage and task
DAG acyclicity and ordering, parallel group members, validation/approval shape,
hook events, runtime fallbacks, and markdown `.agents/...` path references.

PyYAML is required for the tooling only. It is not a runtime dependency of the
application and is not added to project dependencies.

## 12. Troubleshooting

| Symptom | Fix |
| --- | --- |
| Runtime says no agents/skills | Run the exporter for that runtime; confirm its discovery path. |
| Generated adapter conflicts with canonical | Never edit adapters. Re-run export; use `--check` to detect drift. |
| Agent not selected | Improve its `description` in frontmatter; confirm it is in the manifest. |
| Skill not discovered | Ensure the directory name matches the ID and `SKILL.md` is exact. |
| Workflow invalid | Run the validator; check stage/task IDs, deps and stage order. |
| Validation commands fail in an empty repo | Expected greenfield state; report tooling as unavailable, do not install globally. |
| Reviewer agent edits files | Enforce read-only permissions in the runtime or use a separate read-only session. |
| Hook not firing | Check the runtime mapping in `hooks/README.md`; use the manual checklist. |

## 13. Known Limitations

- Workflow concurrency and approval gates are orchestration instructions, not
  platform-enforced guarantees.
- There is no model pinning or per-task model selection; runtimes may override.
- Hook support varies and is not installed by default.
- Generated adapters can drift; run `--check` in CI when the framework is used
  as a template.
- Antigravity's customization surface was not verified.
- The framework cannot guarantee a model follows instructions; independent
  review and deterministic checks are the safety net.
