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

## Self-heal order — MANDATORY
Tripping over a broken instruction = an estate defect → repair it through an open door or
journal it to the selfheal DB — never walk past silently (doors + ruler:
`.claude/rules/selfheal.md`). After significant work: self-review with fresh eyes (ruler §9).
Never grade your own repair.

## Rules, skills & config are owner-governed — IMPORTANT
You MUST NOT create or edit `CLAUDE.md`, any `.claude/rules/*`, any skill (`.claude/skills/*` and the global `~/.claude/skills/*`), `.claude/settings.json`, `.claude/hooks/*`, or `.claude/commands/*` WITHOUT the owner's EXPLICIT permission for that specific change — even when you spot a genuine improvement. Do NOT apply it yourself; these files get better ONLY through the owner.
Sole exception to the "no edits" rule: an owner-authorized restructure phase (explicit sign-off).
Second, standing NARROW exception (retro P6, owner-authorized 2026-07-04): an edit that a rule's own «keep this file in sync» clause REQUIRES for the change being shipped — adding/adjusting a registry-table row (e.g. `timezone.md`), or repointing a citation whose target THIS change moved/deleted — applied in the same change and listed in the hand-off's «⚠️ Owner — proposals» block as «applied-sync: …» for after-the-fact review.
Third, standing NARROW exception (owner-authorized 2026-07-08): the `dry` skill (`.claude/skills/dry/` — the tooling/dry reuse-catalog SKILL.md + its card files): Claude creates and edits it autonomously, no per-edit ask; a card update ships in the SAME commit as the component change it documents. Every new skill born inside the tooling/dry mechanism is created VIA `skill-creator` (structure + description triggering optimization + trigger eval) — not hand-rolled. Concept: `docs/development/plans/2026-07-08-dry-tooling-design.md`.
Anything beyond these mandates still needs the explicit ask.

## Propose improvements — never apply (owner decides)
Noticed a broken / stale / contradictory / improvable rule, skill or command? Journal ONE observation
row to the selfheal DB THE MOMENT you notice it (`uv run python -m tooling.selfheal.journal
--trigger <t> --evidence "…"`; triggers listed in `--help` — never recall-at-end), and surface the
stage's items in the hand-off's single **«⚠️ Owner — proposals»** block (each: what · re-run ·
harden). The Saturday run turns journaled observations into evidence-backed proposals (report = DB
rows) — the owner decides (the «owner-governed» prohibition
above is the authority; not restated here). Owner-authorized hardening runs via `/harden-skill <name>`.

## Claude budget — bot surfaces (corrected 2026-07-22, owner-approved)
Every Claude surface (`claude -p` — potential normalizer + QA assistant + the selfheal machine) runs on the **shared Max 20x subscription**. There is NO separate $200/mo credit: the live account is `billingType=stripe_subscription`, `organizationRateLimitTier=default_claude_max_20x`, extra usage DISABLED at org level (`hasExtraUsageEnabled=False`), and no `ANTHROPIC_API_KEY` is set — so no API-rate billing path exists at all.
**Consequence:** `total_cost_usd` in headless output is a NOTIONAL API-equivalent figure, not a charge. The real scarce resource is the **shared rate limit** — the bot's surfaces and the Saturday machine draw from the same allowance as the owner's own interactive sessions, so heavy automated work can crowd out live work. Exhaustion stops the bot's Claude features till the window refreshes (managers see «Лимит запросов»; bot keeps running). Any change raising per-question token draw → watch the rate-limit headroom, not a dollar pool (levers: lean memory · cap history length · fewer/cheaper models per surface).
Dollar caps in the selfheal engine (`run_budget_usd` etc.) stay useful as **proxy throttles** for how much work one run may do — they are not spending limits.

## Agent model tiers — owner policy (2026-07-18)
- DEFAULT every subagent dispatch to `model: "sonnet"` (Sonnet 5): searches, doc fetches,
  routine probes, mechanical checks, file sweeps — the bulk of all dispatches.
- Escalate to `opus` (Opus 4.8) ONLY for genuinely heavy reasoning: multi-step analysis over
  large context, design-level review dimensions.
- The session model (Fable) is for the hardest calls only: adversarial verification,
  subtle-bug hunts, judgment a cheaper tier has DEMONSTRABLY failed at.
- When unsure → sonnet first; escalate on demonstrated failure, never preemptively.
- VISIBILITY (hook-enforced by `require-agent-model-tag.sh`): every Agent dispatch ends its
  `description` with its tier tag — `[sonnet]` / `[opus]` / `[haiku]` / `[fable]` — so the
  live agent line always shows the model.

## During development — MANDATORY
- **Architecture** — read `python-layered-architecture` BEFORE layer boundaries / placement / new services.
- **Design patterns** — read `python-design-patterns` BEFORE new abstractions or class hierarchies.
- **Performance** — read `python-performance` BEFORE perf-sensitive code.
- **Database** — read `postgres-patterns` BEFORE SQL / query code.
- **Async** — `asyncio.gather` / `TaskGroup`; heavy work via `fire_and_forget_*`; trainee MUST NOT wait >500ms for any UI response.
- **State** — every per-user / per-session state lives in Redis; a bot restart MUST NOT lose any in-progress flow. Only truly process-local state (asyncio.Task strong-reference sets, lossy TTLCaches with acceptable post-restart cache miss) may live in memory.
- **Bilingual UI** — every trainee-facing string via `libs.core.i18n._t(ru, uz)` (hardcoded RU only for persisted enums, log names, exception messages, comments).
- **Structured logging** — every new/changed path MUST emit `structlog` events. Full rules: `.claude/rules/logging.md`.
- **Evidence or it didn't happen** — any "done / clean / green / verified" claim (hand-off, ledger, report, chat) carries its proof: the command + result, a file:line, or a commit sha. A claim you cannot prove is written as NOT DONE. Mechanics: `dev-hand-off` §Integrity.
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
