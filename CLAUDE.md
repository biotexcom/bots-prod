# Call Bot

Telegram bot. Two surfaces: trainee dialing flow (`call_bot/`) and потенциальные pipeline (`potential/`). Webapp Mini App (`webapp/`).

## Stack
- Python 3.13+. Use modern syntax: `X | None`, `list[int]`, PEP 695 generics, `TypeIs`, `type` statement.
- Dependencies via `uv`.
- `.env` mirrors prod. `.env.test` for local dev (`ENV=test`).

## Development cycle — MANDATORY
Each step runs in a FRESH session. At the end of every step you MUST output a handoff message describing what to do in the next session. The user reads it, runs `/clear`, starts a new session, and pastes the message to continue. Skipping a step is forbidden.

1. **Design** — invoke `superpowers:brainstorming`. Research the problem, decide approach, write decisions to `docs/plans/YYYY-MM-DD-<feature>-design.md`. → output handoff → `/clear` → step 2.
2. **Plan** — read `CLAUDE.md` + `.claude/rules/development-plan.md` + the design file. Read every relevant global skill IN MAIN CONTEXT (subagents are forbidden here — they summarize and lose details). Then invoke `superpowers:writing-plans`. Output to `docs/plans/YYYY-MM-DD-<feature>.md` with TDD steps. → output handoff → `/clear` → step 3.
3. **Execute** — invoke `superpowers:executing-plans`. Execute task-by-task IN MAIN CONTEXT. → output handoff → `/clear` → step 4.
4. **Post-work** — runs in a CLEAN session. Strict order, no skip, no parallel: `/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`. Subagents are allowed ONLY in `/pr-review-toolkit:review-pr` — it requires independent evaluation; the main context cannot self-review without confirmation bias. Every other step runs in main context.

Handoff message format (paste verbatim into the new session after `/clear`):
```
Phase <feature> — continue with <next step name>. Read:
- CLAUDE.md
- .claude/rules/development-plan.md
- docs/plans/YYYY-MM-DD-<feature>-design.md
- docs/plans/YYYY-MM-DD-<feature>.md (if it exists yet)

Done so far: <list>.
Next: <concrete next action>.
Watch out for: <any in-flight gotchas>.
```

## Phase context budget — MANDATORY
A phase (rules + skills + design + plan + code changes combined) MUST fit in 200K context tokens. Before starting a phase, estimate the budget. If the estimate exceeds 200K, STOP and propose splitting the phase into sub-phases. Do not start work that will not fit.

## Frozen during phase execution — MANDATORY
While executing a phase plan, you MUST NOT edit:
- `CLAUDE.md`
- `.claude/rules/*.md`
- `.claude/settings.json`, `.claude/hooks/*`, `.claude/commands/*`

Editing meta-configuration mid-phase contaminates context and breaks reproducibility. Rule changes are a separate task with their own design + plan cycle.

## Spec sync — MANDATORY
Every phase plan's FINAL task MUST update or create files under `docs/<project>/` (`docs/call/`, `docs/potential/`, `docs/visa/`) so business specs match implementation. A phase is NOT complete until specs reflect the code.

## Phase completion — MANDATORY
When a phase reaches DONE, DELETE its entry from the `.claude/rules/development-plan.md` backlog entirely. Completed work lives in `git log` and `docs/plans/<phase>-design.md` + `<phase>.md`. The backlog tracks ONLY pending work — every completed entry is dead weight in context.

## Pre-deploy quality gate — MANDATORY
Before `git merge master → main`, run code-quality audits via the project's slash commands and fix every finding. No deploy without a clean audit.

## During development — MANDATORY
- **Architecture** — read `python-layered-architecture` skill BEFORE designing layer boundaries, module placement, or new services.
- **Design patterns** — read `python-design-patterns` skill BEFORE introducing new abstractions or class hierarchies.
- **Performance** — read `python-performance` skill BEFORE writing perf-sensitive code.
- **Database** — read `postgres-patterns` skill BEFORE writing SQL or query code.
- **Async** — parallelize via `asyncio.gather` / `TaskGroup`. Move heavy work to background via `fire_and_forget_*`. Trainee MUST NOT wait more than 500ms for any UI response.
- **Bilingual UI** — every trainee-facing string MUST go through `libs.i18n._t(ru, uz)`. Hardcoded Russian is forbidden except for persisted enum values, log event names, exception messages, and code comments.
- **Structured logging** — every new or changed code path MUST emit `structlog` events. Code without logs is rejected.
- **Bug fixes are scoped to the bug** — fix the reported bug only. Do not refactor surrounding code.

## Git workflow
- `master` — development branch. All work happens here.
- `main` — production branch. Deploy via `git merge master` → push.
- Direct commits to `main` are forbidden.
- Rollback via `git revert` or `git reset` by commit hash.
- No feature branches.

## Reference paths
- Phase backlog: `.claude/rules/development-plan.md`
- Per-phase design + plan: `docs/plans/`
- Business specs: `docs/call/`, `docs/potential/`, `docs/visa/`
- Project rules (auto-loaded every session): `.claude/rules/*.md`

## Markdown style (rules and docs)
- No blank lines between bullet items.
- One blank line before tables and new headings.
- Every blank line wastes context tokens.
