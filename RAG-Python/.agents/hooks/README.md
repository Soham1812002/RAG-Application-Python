# Hooks

`hooks.yaml` declares runtime-neutral lifecycle guardrails. It is **not** an
executable hook configuration for any specific tool: capabilities differ, and no
hook should be installed without the user's approval.

## Events

| Event | When | Typical use |
| --- | --- | --- |
| `session_start` | Before the first action | Load manifest, detect project state |
| `pre_tool_use` | Before a tool/shell command | Block destructive or secret-access operations |
| `post_edit` | After a file edit | Format, lint, quick checks |
| `pre_commit` | Before a commit | Lint, typecheck, tests |
| `task_complete` | Before the final response | Review gate, summary, cleanup check |

Placeholders in `run` commands: `${files}` (changed files), `${root}` (repo root).
Commands are advisory templates; adapt them to the project's actual tooling.

## Runtime mapping

| Runtime | session_start | pre_tool_use | post_edit | pre_commit | task_complete |
| --- | --- | --- | --- | --- | --- |
| Claude Code | `SessionStart` | `PreToolUse` | `PostToolUse` | no native event; git hook/CI | `Stop` |
| OpenCode | plugin/session event | plugin `tool.execute.before` | plugin `tool.execute.after` | git hook/CI | session idle/summary |
| Codex | entrypoint instruction | no native hook | no native hook | git hook/CI | no native hook |
| Antigravity | unverified | unverified | unverified | git hook/CI | unverified |

Details and confidence levels live in `.agents/runtimes/<id>.yaml`. Claude Code
hooks are configured in `.claude/settings.json`; this framework deliberately does
not generate that file because it can change user permissions and command
execution behavior. Add hooks manually after review.

## Fallback protocol

When a runtime has no hook support, the orchestrator performs this checklist:

1. **Start:** read `.agents/manifest.yaml`, `AGENT.md`, detect project state.
2. **Before any destructive command:** stop and request explicit approval with
   the target, impact, backup and rollback plan.
3. **Before reading secrets:** use `.env.example`; request approval only if truly
   necessary.
4. **After edits:** run the project formatter/linter on changed files.
5. **Before commit:** run lint, format check, typecheck and the full test suite.
   Never bypass with `--no-verify`.
6. **Before completion:** confirm independent review for non-trivial changes,
   emit the summary, and list skipped checks with residual risk.

## Safety rules

- Hooks are guardrails, not a security boundary. Permissions and sandboxing must
  also be configured in the runtime.
- Hooks must not print secrets, full request bodies or personal data.
- Hook commands must be idempotent and safe to re-run.
- A hook failure is `block` only when marked `failure: block`. Never convert a
  failing required check into a warning to get green.
- Installing, changing or disabling a hook requires user approval.
- A runtime may execute hooks with broader permissions than the agent. Review
  commands before enabling them.
