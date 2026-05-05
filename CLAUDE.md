# Call Bot

Telegram bot. Two surfaces: trainee dialing flow (`call_bot/`) and потенциальные pipeline (`potential/`). Webapp Mini App (`webapp/`).

## Stack
- Python 3.13+ (PEP 695 generics, modern type syntax).
- Dependencies via `uv`.
- `.env` mirrors prod. `.env.test` for local dev (`ENV=test`).

## Development cycle — MANDATORY
Each step runs in a FRESH session. At the end of every step, output a handoff message describing what to do next; the user runs `/clear`, starts a new session, and pastes the message to continue.

1. **Design** — `superpowers:brainstorming`. Decide approach, write `docs/plans/YYYY-MM-DD-<feature>-design.md`. → handoff → `/clear`.
2. **Plan** — read `CLAUDE.md`, `.claude/rules/development-plan.md`, the design, and every relevant global skill IN MAIN CONTEXT (subagents forbidden — they summarize). Then `superpowers:writing-plans` → `docs/plans/YYYY-MM-DD-<feature>.md` with TDD steps. → handoff → `/clear`.
3. **Execute** — `superpowers:executing-plans`. Task by task in main context. → handoff → `/clear`.
4. **Post-work** — clean session, strict order, no parallel:
   `/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`.
   Subagents are allowed ONLY in `/pr-review-toolkit:review-pr`. If subagents are unavailable, SKIP that step and report — do NOT fall back to a single-context review.

Handoff message format:
```
Phase <feature> — continue with <next step>. Read:
- CLAUDE.md
- .claude/rules/development-plan.md
- docs/plans/YYYY-MM-DD-<feature>-design.md
- docs/plans/YYYY-MM-DD-<feature>.md (if it exists yet)

Done so far: <list>.
Next: <concrete next action>.
Watch out for: <gotchas>.
```

## Phase rules — MANDATORY
- **Context budget**: a phase (rules + skills + design + plan + code combined) MUST fit in 150K context tokens. If the estimate exceeds 150K, STOP and propose splitting into sub-phases.
- **Frozen mid-phase**: while executing a phase plan, do NOT edit `CLAUDE.md`, `.claude/rules/*.md`, `.claude/settings.json`, `.claude/hooks/*`, `.claude/commands/*`. Rule changes are a separate task with their own design + plan.
- **Spec sync**: every phase plan's FINAL task MUST update or create files under `docs/<project>/` (`docs/call/`, `docs/potential/`, `docs/visa/`, `docs/webapp/`) so business specs match implementation. A phase is NOT complete until specs reflect the code.
- **Phase completion**: when a phase reaches DONE, DELETE its entry from `.claude/rules/development-plan.md` backlog. Completed work lives in `git log` and `docs/plans/`. The backlog tracks ONLY pending work.

## Pre-deploy gate — MANDATORY
Before `git merge master → main`, run code-quality audits via the project's slash commands. Fix every finding. No deploy without a clean audit.

## During development — MANDATORY
- **Architecture** — read `python-layered-architecture` skill BEFORE designing layer boundaries, module placement, or new services.
- **Design patterns** — read `python-design-patterns` BEFORE introducing new abstractions or class hierarchies.
- **Performance** — read `python-performance` BEFORE writing perf-sensitive code.
- **Database** — read `postgres-patterns` BEFORE writing SQL or query code.
- **Async** — parallelize via `asyncio.gather` / `TaskGroup`. Heavy work in background via `fire_and_forget_*`. Trainee MUST NOT wait more than 500ms for any UI response.
- **Bilingual UI** — every trainee-facing string via `libs.i18n._t(ru, uz)`. Hardcoded Russian forbidden except for persisted enum values, log event names, exception messages, and code comments.
- **Structured logging** — every new or changed code path MUST emit `structlog` events. No logs = code rejected.

## Git workflow
- `master` — dev branch. All work happens here.
- `main` — prod branch. Deploy via `git merge master` → push.
- Direct commits to `main` are forbidden.
- Rollback via `git revert` or `git reset` by hash.
- No feature branches.

## Reference paths
- Phase backlog: `.claude/rules/development-plan.md`
- Per-phase design + plan: `docs/plans/`
- Business specs: `docs/call/`, `docs/potential/`, `docs/visa/`, `docs/webapp/`
- Project rules (auto-loaded every session): `.claude/rules/*.md`

## Markdown style
No blank lines between bullet items. One blank line before tables and headings only. Every blank line wastes context.
