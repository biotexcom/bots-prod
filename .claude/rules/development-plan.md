# Development Plan
All content in this file MUST be in English.

## Phase entry format — MANDATORY
Each phase in the backlog below is 1-2 lines maximum: title + status + design + plan paths. Full scope, motivation, decisions, pre-mortems, evidence tables live in `docs/plans/YYYY-MM-DD-<phase>-design.md`. The TDD-step plan lives in `docs/plans/YYYY-MM-DD-<phase>.md`.

The workflow (brainstorm → design → plan → execute → post-work), context budget cap, frozen-during-execution rule, spec-sync rule, and pre-deploy gate all live in root `CLAUDE.md`. This file is only the backlog and the skill checklists.

## Skill checklist — BEFORE writing a plan
Read each global skill in full (SKILL.md + relevant `references/`), one by one, IN MAIN CONTEXT using the Read tool. After each, check the plan idea against it. Subagents are forbidden — they summarize and lose details.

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

## Skill checklist — AFTER plan, BEFORE implementation
Read each, re-check the plan, fix gaps. IN MAIN CONTEXT.

1. `~/.claude/skills/structured-logging/SKILL.md` — log levels, PII, event names
2. `~/.claude/skills/python-testing-strategies/SKILL.md` — missing test cases
3. `~/.claude/skills/test-quality/SKILL.md` — untested edge cases, mutation gaps

## Test scope
- Default: `pytest tests/call_bot/ tests/libs/ tests/potential/` (~15s).
- Full suite: `pytest tests/`.

## Multi-phase context handoff
After every completed phase of a multi-phase plan, self-assess context usage. If estimate is ≥ 50%, do NOT start the next phase — output a handoff prompt for a clean session and stop.

**Why 50%:** the harness loads ~10–15% just for setup. At 50% used, ~35% productive work remains for the next session — enough for 2–3 atomic tasks. At 60–70% used the next session is already in compaction zone where context fidelity drops.

**Self-assessment signals** (Claude has no token introspection — heuristics):
- ≥3 large files read into context this session
- ≥2 long pytest stack-traces or full-file dumps
- ≥10 separate tool results returned this session
- Any single message that triggered "Output too large" persistence

Hit any two → assume ≥ 50%.

**Handoff prompt format** (paste verbatim into a new session after `/clear`):
```
Phase <feature> — continue with Phase <next>. Read:
- CLAUDE.md (workflow + mandatory rules)
- .claude/rules/development-plan.md (backlog + skill checklists)
- docs/plans/YYYY-MM-DD-<feature>-design.md
- docs/plans/YYYY-MM-DD-<feature>.md (checkboxes updated to Phase <last_done>)
- <any rule files this phase will modify, e.g. .claude/rules/handlers.md>

Done (on master): Phase <list of done phases>.
Next: Phase <next_phase>, Task <next_task>.
Watch out for: <any in-flight gotchas or known consumer breakage to fix first>
```

**Exception:** if the next task is the LAST one in the phase AND it's a one-line fix — finish it inline, then issue the handoff before the next phase.

## Backlog

### call_bot
| Phase | Status | Design | Plan |
|---|---|---|---|
| 83 — SIP cause codes (FAIL/18, FAIL/31, FAIL/65) + retry card + auto-trash | scoped | `docs/plans/2026-05-05-phase-83-design.md` | — |

### potential
Completed phases S1a–S13: see `docs/plans/` and `git log --oneline`. Architecture: `docs/potential/architecture.md`. Business specs: `docs/potential/*.md`.

| Phase | Status | Design | Plan |
|---|---|---|---|
| S14 — Card text + icon overhaul + remove per-card История | partial | `docs/plans/2026-05-02-phase-s14-design.md` | `docs/plans/2026-05-04-phase-s14.md` |
| S15 — Two-doctor verdict (surrogate + donor program) | scoped | `docs/plans/2026-05-02-phase-s15-design.md` | — |
| S16 — Финализация: ДИФ + Улетела + 4-category model | scoped | `docs/plans/2026-05-04-phase-s16-design.md` | — |
| S17 — Унификация preconfirm UX (В архив + В обзвон) | scoped | `docs/plans/2026-05-04-phase-s17-design.md` | — |
| S18 — List view overhaul (post-S14/S15/S16/S17 alignment) | scoped | `docs/plans/2026-05-04-phase-s18-design.md` | — |

**Sequencing:** S14 → S15 → S16 → S17 → S18 (each depends on the prior). S17 may run in parallel after S14+S15+S16 land.

## Persistent project rules (apply to every phase)
- **Bilingual UI** — every trainee-facing string via `libs.i18n._t(ru, uz)`. Hardcoded Russian forbidden except for persisted enum values, log event names, exception messages, code comments. See `docs/potential/architecture.md §0` and `.claude/rules/templates.md`.
- **State persistence** — every per-user / per-session state lives in Redis. Bot restart MUST NOT lose any in-progress trainee flow. Only truly process-local state (asyncio.Task strong-reference sets, TTLCaches with acceptable post-restart cache miss) is allowed in memory.
