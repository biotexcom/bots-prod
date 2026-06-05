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

1. **Design** — `superpowers:brainstorming` → write `docs/plans/YYYY-MM-DD-<feature>-design.md` → handoff → `/clear`. The design MUST already draft BOTH specs of every touched feature — the manager-facing behaviour (every screen + EVERY possible outcome) AND the system changes — so nothing is invented later.
2. **Plan** — read `CLAUDE.md` + this file + the design + the skill checklists below IN MAIN CONTEXT. Then `superpowers:writing-plans` → write `docs/plans/YYYY-MM-DD-<feature>.md` → handoff → `/clear`. The plan MUST re-review both drafted specs ("what did we miss — is every possible result covered?") and make its FINAL task write/refresh the PAIR: `docs/<project>/<feature>.md` (manager, clean) + `docs/<project>/system/<feature>.md` (technical).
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
| UZ phone too strict — `parse_uz_phone` `is_valid`→`is_possible` (code 96 blocked) + remove call-guard popup in `card.py` | scoped | `docs/plans/2026-06-03-webhook-ip-address-design.md` (section "SEPARATE BUGFIX — UZ phone validation too strict") | — |
| обзвон «готово = выбран итог» (done-by-disposition) — fixes called-without-итог dropping out: `done == disposition` (single predicate), blue until итог, stable Redis list, `/start` re-renders only (reconcile removed), wrong-phone → auto-trash via `move_to_trash` | scoped | `docs/plans/2026-06-05-obzvon-done-by-disposition-design.md` | — |

### potential

| Phase | Status | Design | Plan |
|---|---|---|---|
| List = card: single source for track B — list reads the same per-stage states (`compute_analyses/doctor_1st/doctor_2nd/treatment`) as the card; `↳` line + `priority_group` from ONE stage object; monolith `compute_track_b`/`AnalysisTrackState` FULLY REMOVED (residual card coupling = 4 flow lines + `event_id` on `TreatmentState`); project-wide icon registry `render/action_icon.py` (all 9 potential action icons) + ALL ~28 potential render files re-pointed (variant B) + no-hardcoded-icon drift-lock; shared active-line builder card+list+idle+test; drift-lock icon(`↳`)==icon(group); 💤 fallback in `build_list_text`. Obzvon icons are a separate domain (untouched). Fixes «doctor2 doesn't win the row», blank row, broken order | scoped | `docs/plans/2026-06-05-potential-list-unify-stage-states-design.md` | — |

### ad_telegram (public lead capture — 3 phases, AD1→AD2→AD3)
| Phase | Status | Design | Plan |
|---|---|---|---|

### ad_whatsapp (WhatsApp ad intake — 3 phases, W1→W2→W3)
| Phase | Status | Design | Plan |
|---|---|---|---|
| W2 — WhatsApp webhook intake + migration 011 + parked + WA badge | scoped | `docs/plans/2026-05-31-ad-whatsapp-w2-webhook-intake-design.md` | — |
| W3 — reconciliation poller (chakrahq API safety net) | scoped | `docs/plans/2026-05-31-ad-whatsapp-w3-poller-design.md` | — |

### analytics (conversational analyst — EXTEND the QA assistant with live data, 4 stages S1→S4)
NOT a new project. EXTEND existing `qa-assistant/` (already knows the domain via its spec Skills) with read-only DB access. PRIMARY mode = conversation (owner asks in words, gets human answer); buttons optional. Human language enforced in the «brain» (forbidden-terms list + code→human dictionary = the specs + golden examples + self-check + drift-lock test). 4 answer sources: style (brain) · domain (specs) · numbers (DB) · owner experience (note → later derived from data). Umbrella design: `docs/plans/2026-06-05-analytics-assistant-design.md`. Split into PLANS per stage.
| Phase | Status | Design | Plan |
|---|---|---|---|
| S1 — conversational assistant with data (no behaviour log): give existing `qa-assistant/` read-only DB access (`ClaudeProcessManager --mcp-config` + read-only Postgres role + VIEW over `managers` excluding `*_password`) + «brain» (human language: forbidden-list + code→human dictionary + golden examples + self-check) + drift-lock test + role-gating (owner=all) + first data cut «Реклама» (all in `contacts`) + sequence anomalies (from `candidate_events`) + daily auto-digest to owner. Conversation is primary; buttons optional | scoped | `docs/plans/2026-06-05-analytics-assistant-design.md` | — |
| S2 — `behaviour_events` table (type+jsonb) + fire-and-forget sink in `BehaviourLogMiddleware` + `ad_lead_*` intake events → «who entered the bot but didn't finish», button sequences, «what they typed» | scoped | `docs/plans/2026-06-05-analytics-assistant-design.md` | — |
| S3 — operator coach «Мои задачи» (self-scoped to own `manager_id`, hard-bound server-side) | scoped | `docs/plans/2026-06-05-analytics-assistant-design.md` | — |
| S4 — explore: girl dossier 360° + charts (self-hosted QuickChart) + CSV export + full сквозная funnel | scoped | `docs/plans/2026-06-05-analytics-assistant-design.md` | — |

### infra
| Phase | Status | Design | Plan |
|---|---|---|---|
| QA assistant — speed up answers: keep Sonnet + CLAUDE_CODE_EFFORT_LEVEL=low (QA only via extra_env) + auto-generated topic→skill map in system prompt (source `docs/qa/system/assistant-claude.md` + `setup_qa_assistant.sh`, skip specs-index turn) + broad-vs-specific brevity + max_turns cap + idle-timeout safety net in shared `ClaudeProcessManager` | planned | `docs/plans/2026-06-03-qa-assistant-stream-timeout-design.md` | `docs/plans/2026-06-03-qa-assistant-stream-timeout.md` |
| Webhook IP-pin — pass optional `telegram_webhook_ip` from settings into `_setup_webhook` + `_set_webhook_forever` so `setWebhook` skips DuckDNS resolution (Telegram → fixed EC2 IP, TLS still by host via SNI); prod-path only (ngrok dev forced `None`); empty = DNS fallback. Fixes recurring `Failed to resolve host` webhook outage | scoped | `docs/plans/2026-06-03-webhook-ip-address-design.md` | — |

## Persistent project rules (apply to every phase)
- **Bilingual UI** — every trainee-facing string via `libs.i18n._t(ru, uz)`. Hardcoded Russian forbidden except for persisted enum values, log event names, exception messages, code comments. See `.claude/rules/templates.md`.
- **State persistence** — every per-user / per-session state lives in Redis. Bot restart MUST NOT lose any in-progress trainee flow. Only truly process-local state (asyncio.Task strong-reference sets, TTLCaches with acceptable post-restart cache miss) is allowed in memory.
- **100% behavioural log** — every manager action (button, text, LLM reply, popup, call) is captured centrally via `BehaviourLogMiddleware` and attributed to the manager (`manager_id` + pseudonym) AND the contact (`contact_id` from the opened-card session) in contextvars; new features inherit this, a drift-lock test is mandatory.
- **Spec style — TWO synced files per feature (`docs/<project>/`)** — every feature owns a PAIR: `docs/<project>/<feature>.md` (**MANAGER spec** — COMPLETE behaviour + EVERY possible outcome for a non-technical reader; STRICT-RULE banner, numbered sections, screen mock-ups in fences, RU/UZ tables; NO code/variable names/DB columns; **this is the source of the in-bot assistant's Skill**) AND `docs/<project>/system/<feature>.md` (**SYSTEM spec** — the living technical reference: screens↔files, data, flows, invariants, every branch/result). **`system/` is MANDATORY; ALL technical detail lives there ONLY; the flat level is clean manager prose ONLY — the assistant's Skills come from `docs/<project>/*.md` only (non-recursive), never `system/`.** Both are drafted in Design, re-reviewed in Plan ("what did we forget — all results covered?"), and finalized as the phase's FINAL task. One file = one feature; new feature → new pair, don't bloat an existing file. Templates: `docs/potential/list.md`, `docs/call/add-contact.md`. **Assistant delivery = Skills (not eager rules):** each manager spec is itself a self-contained `SKILL.md` (≤500 lines, no bundled files, frontmatter `description`); `setup_qa_assistant.sh` generates `qa-assistant/.claude/skills/<project>-<feature>/SKILL.md` from EVERY flat manager spec (never `system/`), plus a `specs-index` skill; generic loop over projects; `settings.json` denies Read/Bash and allows `Skill`; progressive disclosure (descriptions at start, body on demand). Mirror of `CLAUDE.md` § SPEC SYNC.
- **English skills + RU/UZ strings table (MANDATORY) — mirror of `CLAUDE.md` § ENGLISH SKILLS + RU/UZ STRINGS TABLE.** A MANAGER skill is written ENTIRELY in English — prose AND screen mock-ups (English placeholders; sample names transliterated; dates in English form, e.g. `🌙 25 May · in 5 days`); on-screen labels are referenced in prose by emoji + an English word (`🟢 Started`). **EVERY Russian/Uzbek on-screen string lives ONLY in a per-skill `## Все строки (RU / UZ)` table** (grouped: buttons / popups / prompts / card-line formats) PLUS any `| State | RU | UZ |` format tables, **Uzbek VERBATIM from the rendering code** (`_t(ru=…, uz=…)` in `templates/*.py`, `weekday.py`, `relative_date.py`) — NEVER invented; grep the feature's `_t` pairs first (this also catches drift — e.g. a wrong label `🟢 Пришла`→`🟢 Сдала`, wrong UZ `Oylik`→`Hayz`). **NO Russian anywhere outside those RU/UZ tables** (not in prose, not in mock-ups); the only Cyrillic allowed outside is a code-literal label identical in both languages (e.g. `ИМТ`). Emoji-only buttons (`[🆕]`, `[1][2][3]`, `[🌙💊]`) + sample data (names/cities) carry no language. Build/refresh the table from code at the spec-finalize FINAL task of Execute AND whenever authoring/splitting any manager skill; ≤ 500 lines (split, never trim into `system/`); `system/` twins stay English. **WHY:** the manager never reads the skill; the in-bot assistant reads it and answers in the manager's language by pulling the RU **or** UZ form from the table — an all-English skeleton means Russian can never leak into an Uzbek answer (the assistant's `docs/qa/system/assistant-claude.md` carries the matching runtime rule). **ENFORCED by a drift-lock test** (`tests/libs/docs/`) that fails on any Cyrillic outside the RU/UZ tables. SUPERSEDES the former "RU mock-up + `Text buttons (RU / UZ)` line + pair every string ≥ once inline" rule.
