# Git Conventions

**Applies to:** every agent and every change. These rules protect reviewability,
history and recoverability.

## 1. Agent Boundaries

- **Do not run `git init`, commit, push, tag, merge, rebase, cherry-pick or
  deploy unless the user explicitly asks.** This repository is not currently a
  git repository; initializing one requires approval.
- Never use `--no-verify`, `--force`, `--force-with-lease`, `git reset --hard`,
  `git clean -fd`, or history rewrites without explicit approval.
- Never amend, rebase or force-push a commit that is not yours or has been
  shared.
- Stage only the files you changed for the task. Do not stage unrelated user
  modifications, generated artifacts or secrets.
- If the working tree contains changes you did not make, leave them untouched and
  mention them in the summary.
- Do not commit `.env`, credentials, databases, coverage output, build caches or
  virtualenvs.

## 2. Branches

- Branch from the current default branch unless told otherwise.
- Use `<type>/<short-kebab-summary>`:
  - `feat/task-pagination`
  - `fix/tenant-invoice-leak`
  - `refactor/extract-auth-dependency`
  - `docs/agent-framework`
  - `chore/update-dependencies`
- Keep one logical change per branch. Do not mix a refactor, a dependency bump
  and a feature in one branch.
- Rebase only your own unshared branch; otherwise merge the default branch in.

## 3. Commits

Use Conventional Commits:

```text
<type>(<scope>): <imperative summary>

<body: why, what changed, notable trade-offs>

Refs: <issue/ticket>
```

Allowed types: `feat`, `fix`, `refactor`, `test`, `docs`, `chore`, `perf`,
`build`, `ci`, `revert`.

Rules:

- Subject ≤ 72 characters, imperative mood, no trailing period.
- Body explains **why**, not a restatement of the diff.
- One coherent change per commit; mechanical moves separate from behavior change.
- Reference the issue when one exists.
- A breaking change uses `!` or a `BREAKING CHANGE:` footer and explains the
  migration path.
- Do not include generated lockfile churn without the dependency change that
  caused it.

## 4. Pull Requests

- Title follows the commit convention.
- Description states: problem, approach, acceptance criteria, test evidence,
  contract/migration impact, risks, and rollback notes.
- Include screenshots or recordings for UI changes when possible.
- Link the plan/ADR and list the agents/reviewers involved when relevant.
- Keep PRs reviewable: aim for < 400 changed lines. Split larger work into
  stacked or sequential PRs.
- Do not open a PR with failing required checks or a known blocker.
- Mark draft until validation and review are complete.

## 5. Review and Merge

- At least one independent review is required for non-trivial changes; two for
  auth, payments, data migrations or other high-risk surfaces.
- The author does not approve their own change.
- All blocker/major findings must be resolved or explicitly accepted by the user.
- Required CI checks must pass. Skips must be documented and approved.
- Prefer squash-merge for feature branches with noisy history; preserve
  meaningful commits when the project uses merge commits. Follow the repository
  setting.
- Delete the branch after merge unless the project retains release branches.
- Never merge with unresolved conflicts, secrets or debug artifacts.

## 6. Tags and Releases

- Tags follow the project's versioning scheme (`vMAJOR.MINOR.PATCH` by default).
- Release notes summarize user-visible changes, breaking changes and migrations.
- Do not tag or publish from an unmerged, unvalidated branch.
- A release requires explicit approval and a rollback plan for migrations.

## 7. Working With Agent Changes

- Before editing, run `git status --short` and `git diff` to understand existing
  work.
- After editing, inspect `git diff` for accidental changes before reporting.
- Never revert someone else's uncommitted work to resolve a conflict; ask.
- If a validation command modifies tracked files (formatting, snapshots),
  review and report that change explicitly.
- Commit only when asked, and only after the final summary has been shared.

## 8. Forbidden Operations

Without explicit, specific approval:

- `git push --force` / `--force-with-lease` to shared branches
- `git reset --hard`, `git clean -fd`, `git checkout -- .`
- `git rebase -i` on shared history
- `git filter-branch` / `git filter-repo`
- deleting branches, tags or releases
- amending published commits
- committing secrets or large binaries
- creating tags or publishing packages

## 9. Recovery

If a mistake is made:

1. Stop and record the exact commands and current `git status`.
2. Do not attempt destructive recovery (reset/clean) without approval.
3. Use read-only inspection (`git reflog`, `git log`, `git diff`) to identify
   the lost state.
4. Propose a recovery plan and wait for approval before executing it.
