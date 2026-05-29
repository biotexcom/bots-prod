# Development Plan
All content in this file MUST be in English.

## Phase entry format — MANDATORY
Each phase in the backlog below is 1-2 lines maximum: title + status + design + plan paths. Full scope, motivation, decisions, pre-mortems, evidence tables live in `docs/plans/YYYY-MM-DD-<phase>-design.md`. The TDD-step plan lives in `docs/plans/YYYY-MM-DD-<phase>.md`.

## Phase completion — MANDATORY
**WHEN A PHASE IS DONE, YOU MUST DELETE ITS ROW FROM THE BACKLOG TABLE BELOW. NO EXCEPTIONS.** The backlog tracks ONLY pending work — completed phases live in `git log` + `docs/plans/`. Skipping this step is FORBIDDEN.

## Read before every step — MANDATORY
**BEFORE STARTING ANY STEP (Design / Plan / Execute / Post-work), YOU MUST FULLY READ THIS FILE END TO END AND FOLLOW IT EXACTLY.** NO SKIMMING. NO ASSUMPTIONS FROM PRIOR SESSIONS. The cycle order, post-work order, skill checklists, and persistent project rules below are MANDATORY — not suggestions.

## Cycle — MANDATORY (mirror of root `CLAUDE.md`)
Each step runs in a FRESH session. At the end of every step, output a handoff message describing what to do next. The user reads it, runs `/clear`, starts a new session, and pastes the message to continue.

1. **Design** — `superpowers:brainstorming` → write `docs/plans/YYYY-MM-DD-<feature>-design.md` → handoff → `/clear`.
2. **Plan** — read `CLAUDE.md` + this file + the design + the skill checklists below IN MAIN CONTEXT. Then `superpowers:writing-plans` → write `docs/plans/YYYY-MM-DD-<feature>.md` → handoff → `/clear`.
3. **Execute** — `superpowers:executing-plans` → handoff → `/clear`.
4. **Post-work** — clean session. See section below.

Subagents are FORBIDDEN in steps 1, 2, 3, and in every post-work step EXCEPT `/pr-review-toolkit:review-pr`. The whole cycle is a strict mandate, not a recommendation.

## Skill checklist — BEFORE writing a plan
Read skills IN MAIN CONTEXT using the Read tool (subagents FORBIDDEN — they summarize and lose details).

Look at the design's «Files affected» / «File map». For each skill below decide yourself: relevant or not. **When in doubt — READ.**

Available skills (decide per skill — read or skip):

1. `~/.claude/skills/python-design-patterns/SKILL.md` — patterns, SOLID, no God classes
2. `~/.claude/skills/python-performance/SKILL.md` — data structures, no O(n²), caching
3. `~/.claude/skills/postgres-patterns/SKILL.md` — asyncpg CRUD, Pool DI, indexes, data types, N+1, batch inserts
4. `~/.claude/skills/python-layered-architecture/SKILL.md` — layers, imports direction, placement
5. `~/.claude/skills/python-idioms/SKILL.md` — anti-patterns, modern syntax
6. `~/.claude/skills/async-python-patterns/SKILL.md` — fire-and-forget, blocking, cancellation
7. `~/.claude/skills/error-handling-patterns/SKILL.md` — bare except, swallowed errors
8. `~/.claude/skills/fastapi-patterns/SKILL.md` — DishkaRoute, FromDishka, response_model, auth, error codes
9. `~/.claude/skills/docker-patterns/SKILL.md` — Dockerfile, compose, volumes, lifecycle, security
10. `~/.claude/skills/docker-networking-images/SKILL.md` — networks, DNS, healthchecks, compose snippets
11. `~/.claude/skills/redis-patterns/SKILL.md` — redis-py async, data structures, caching, Docker Redis
12. `~/.claude/skills/telegram-features/SKILL.md` — Bot API + aiogram 3.x, FSM, callback_data limits, error matrix
13. `~/.claude/skills/python-testing-strategies/SKILL.md` — pyramid, AsyncMock, fixtures, MockTelegramBot
14. `~/.claude/skills/structured-logging/SKILL.md` — structlog, contextvars, event names, no PII
15. `~/.claude/skills/test-quality/SKILL.md` — untested edge cases, mutation gaps

### Audit trail — MANDATORY in the plan
The plan's «Read before executing» block MUST list:
- Skills you READ — one-line «why» per skill (e.g. «phase modifies handlers/»).
- Skills you SKIPPED — one-line «proof» per skill (e.g. «File Map has no migrations»).

A plan WITHOUT the audit trail is REJECTED — `/clear`, restart Plan step.

## Test scope
- Default: `pytest tests/call_bot/ tests/libs/ tests/potential/` (~15s).
- Full suite: `pytest tests/`.

## Post-work — STRICTLY SEQUENTIAL (runs in a CLEAN session)
Strict order. No skip. No reorder. No parallel. The whole post-work runs in a fresh session — `/clear` after Execute, then start post-work.

1. `/lint` — ruff + mypy + PyCharm diagnostics. Fix all issues. Main context.
2. `/test-quality` — hypothesis + manual mutation analysis. Main context.
3. `/audit` — complexity, dead code, security, typing, error handling. Main context.
4. `/pr-review-toolkit:review-pr` — **subagents REQUIRED here** (the only step where they're allowed). Review needs independent evaluation; the main context cannot self-review without confirmation bias. Each agent does ONE pass (code-review / simplifier / silent-failure / type-design / comment / test-coverage) on the full `main..HEAD` diff. Parallel OK — they don't share state. Fix every finding before proceeding.
5. `/commit` — main context.

## Backlog

### call_bot
| Phase | Status | Design | Plan |
|---|---|---|---|
| 83 — SIP cause codes (FAIL/18, FAIL/31, FAIL/65) + retry card + auto-trash | scoped | `docs/plans/2026-05-05-phase-83-design.md` | — |
| 84 — Webhook render retry + refresh silent exit fix | designed | `docs/plans/2026-05-18-phase-84-design.md` | — |

### potential

| Phase | Status | Design | Plan |
|---|---|---|---|
| S33 — pipeline analytics: manager action tracking + order compliance | symbolic | — | — |
| S34 — Claude Code normalization service (Channels + CLAUDE.md rules) | symbolic | `docs/plans/2026-05-17-phase-s34-design.md` | — |
| S60 — Block tab switching from 📞 Обзвон when not on list | designed | `docs/plans/2026-05-27-phase-s60-design.md` | — |

### ad_telegram (public lead capture — 3 phases, AD1→AD2→AD3)
| Phase | Status | Design | Plan |
|---|---|---|---|
| AD1 — libs validated text-step engine (text_step + autodelete + parse_uz_phone) | designed | `docs/plans/2026-05-29-ad1-libs-text-step-design.md` | — |
| AD2 — ad_telegram public intake → contact (flow, migrations source/receives_ad_leads, round-robin, dedup, anti-abuse) | designed | `docs/plans/2026-05-29-ad2-intake-design.md` | — |
| AD3 — instant priority batch injection + 📱 badge + live render (edge cases A–I) | designed | `docs/plans/2026-05-29-ad3-batch-injection-design.md` | — |

### infra
| Phase | Status | Design | Plan |
|---|---|---|---|
| migration-ordering-fix — fresh-DB deploy crashes (call_bot/005 needs candidate_events from potential/001; runner applies call_bot before potential). Guard 005 with to_regclass. Current prod NOT affected | designed | `docs/plans/2026-05-29-migration-ordering-fix-design.md` | — |

## Persistent project rules (apply to every phase)
- **Bilingual UI** — every trainee-facing string via `libs.i18n._t(ru, uz)`. Hardcoded Russian forbidden except for persisted enum values, log event names, exception messages, code comments. See `.claude/rules/templates.md`.
- **State persistence** — every per-user / per-session state lives in Redis. Bot restart MUST NOT lose any in-progress trainee flow. Only truly process-local state (asyncio.Task strong-reference sets, TTLCaches with acceptable post-restart cache miss) is allowed in memory.
- **Spec style (`docs/<project>/`)** — the business spec describes the COMPLETE implemented behaviour FOR A NON-TECHNICAL READER (manager/owner): every screen, button, message, validation, popup, bilingual RU/UZ. NO code, variable names, DB columns, or programming terms. Open with a STRICT-RULE banner; numbered sections; screen mock-ups in fences; RU/UZ tables. Templates: `docs/potential/list.md`, `docs/call/add-contact.md`. Mirror of `CLAUDE.md` § SPEC SYNC — written/updated as the phase's final task.
