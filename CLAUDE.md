# Call Bot

Telegram bot. Two surfaces: trainee dialing flow (`apps/call_bot/`) + потенциальные pipeline (`apps/potential/`). Webapp Mini App (`webapp/`).

## Stack
- Python 3.13+ (PEP 695 generics, modern type syntax). Dependencies via `uv`.
- `.env` mirrors prod; `.env.test` for local dev (`ENV=test`).
- Run: `ENV=test uvicorn main:create_app --factory --port 8080 --reload`
- Lint/types: `/lint` (ruff + mypy).

## Development process — MANDATORY
Every feature moves through **Design → Plan → Execute → Post-work**, each a FRESH `/clear`'d session.
**The cycle, hand-off rules, stage detail + backlog live in `.claude/rules/process.md` (the route) + the `dev-*` skills it invokes. At the START of every session, read `process.md` and follow it EXACTLY.**

## Rules, skills & config are owner-governed — IMPORTANT
You MUST NOT create or edit `CLAUDE.md`, any `.claude/rules/*`, any skill (`.claude/skills/*` and the global `~/.claude/skills/*`), `.claude/settings.json`, `.claude/hooks/*`, or `.claude/commands/*` WITHOUT the owner's EXPLICIT permission for that specific change — even when you spot a genuine improvement. Do NOT apply it yourself; these files get better ONLY through the owner.
Sole exception to the "no edits" rule: an owner-authorized restructure phase (explicit sign-off).
Second, standing NARROW exception (retro P6, owner-authorized 2026-07-04): an edit that a rule's own «keep this file in sync» clause REQUIRES for the change being shipped — adding/adjusting a registry-table row (e.g. `timezone.md`), or repointing a citation whose target THIS change moved/deleted — applied in the same change and listed in the hand-off's «⚠️ Owner — proposals» block as «applied-sync: …» for after-the-fact review. Anything beyond that mandate still needs the explicit ask.

## Propose improvements — never apply (owner decides)
Spotted a rule / skill / **command** that is broken, stale, contradictory, unused, or improvable — including «this skill or command should be hardened/verified with `/harden-skill`» or «this command itself needs fixing»? Append ONE line to `docs/development/process-observations.md` **THE MOMENT you notice it** (format + trigger list are in the file; covers friction AND improvement ideas alike — never recall-at-end), then at the END of the stage ALSO surface the stage's items in the hand-off as ONE clear, separate **«⚠️ Owner — proposals»** block (each: what to fix · re-run · harden) so the owner can NEVER miss it. Weekly `/process-retro` clusters the accumulator into evidence-backed proposals. Propose ONLY — never apply without the owner's explicit go.
**Hardening / verifying a skill:** once the owner authorizes making an existing skill or slash-command reliable (or verifying one), use `/harden-skill <name>` — it tightens the gate into a per-step ledger, installs a pre-tested enforcement hook, and verifies it deterministically. It is the tool to use AFTER the owner's go (this owner-governed rule still applies) — never a licence to self-edit skills.

## Claude budget — bot surfaces (since 2026-06-15)
Bot's Claude features (`claude -p` / Agent SDK — potential normalizer + QA assistant) bill from a SEPARATE **$200/mo credit (Max 20x, API rates)** — NOT the subscription weekly limit. Exhaustion stops the bot's Claude features till refresh (managers see «Лимит запросов»; bot keeps running). Any change raising per-question token draw → check the "Agent SDK" line in Usage after deploy (levers if burning fast: lean memory · extra-usage top-up · cap history length).

## During development — MANDATORY
- **Architecture** — read `python-layered-architecture` BEFORE layer boundaries / placement / new services.
- **Design patterns** — read `python-design-patterns` BEFORE new abstractions or class hierarchies.
- **Performance** — read `python-performance` BEFORE perf-sensitive code.
- **Database** — read `postgres-patterns` BEFORE SQL / query code.
- **Async** — `asyncio.gather` / `TaskGroup`; heavy work via `fire_and_forget_*`; trainee MUST NOT wait >500ms for any UI response.
- **State** — every per-user / per-session state lives in Redis; a bot restart MUST NOT lose any in-progress flow. Only truly process-local state (asyncio.Task strong-reference sets, lossy TTLCaches with acceptable post-restart cache miss) may live in memory.
- **Bilingual UI** — every trainee-facing string via `libs.core.i18n._t(ru, uz)` (hardcoded RU only for persisted enums, log names, exception messages, comments).
- **Structured logging** — every new/changed path MUST emit `structlog` events. Full rules: `.claude/rules/logging.md`.
- **Monorepo boundaries** — cross-project imports (`call_bot` ↔ `potential` ↔ `qa` ↔ `visa`) FORBIDDEN; shared → `libs/` (drift-locked).
- **DRY** — extract duplication (in-project → `common/`; across → `libs/`; rule of three).
- **Architecture up front** — scalable patterns from the start, NO speculative abstraction (YAGNI). Stack LOCKED: modular monolith, layered via Dishka, in-process — NO microservices / broker / CQRS without sign-off.

## Pre-deploy gate — MANDATORY
Before `git merge master → main`, run code-quality audits via the slash commands. Fix every finding. No deploy without a clean audit.

## Git workflow
- `master` = dev (all work here). `main` = prod (deploy via `git merge master` → push).
- Direct commits to `main` FORBIDDEN. No feature branches. Rollback via `git revert` / `git reset`.
- **Commits & deploys:** only the dev cycle's OWN commits are pre-authorized (Execute checkpoint, Post-work fix, every stage's hand-off/backlog). Any OTHER commit, any PUSH, any DEPLOY → owner's explicit ask.

## Scratch & throwaway files — `others/`
Anything not meant to live in the repo — temporary or experimental scripts, one-off/ad-hoc commands, scratch data, probe output, notes-to-self — goes in `others/` at the repo root (gitignored, never tracked). Do NOT scatter such files across the tree or commit them. Reusable tooling that SHOULD be tracked keeps its proper home (`scripts/`, `libs/`, `apps/`, …) — `others/` is only for throwaway.

## Reference paths
- Dev-process route: `.claude/rules/process.md`; stage skills: `.claude/skills/dev-*`.
- Backlog: `docs/development/backlog.md`. Designs+plans: `docs/development/plans/`. Hand-offs: `docs/development/handoff/`.
- Manager skills: `ai/surfaces/qa-assistant/<proj>/skills/`. System specs: `docs/system/apps/<proj>/` + `docs/system/libs/`. Project rules (auto-loaded): `.claude/rules/*.md`.

## Markdown style
No blank lines between bullet items. One blank line before tables and headings only.
