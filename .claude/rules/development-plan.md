# Development Plan
All content in this file MUST be in English.

## Phase entry format — MANDATORY
Each phase in the backlog below is 1-2 lines maximum: title + status + design + plan paths. Full scope, motivation, decisions, pre-mortems, evidence tables live in `docs/plans/YYYY-MM-DD-<phase>-design.md`. The TDD-step plan lives in `docs/plans/YYYY-MM-DD-<phase>.md`.

## Phase completion — MANDATORY
**WHEN A PHASE IS DONE, YOU MUST DELETE ITS ROW FROM THE BACKLOG TABLE BELOW AND DELETE ITS HAND-OFF FILE `docs/handoff/<phase>.md` (per §"Hand-off file — MANDATORY"). NO EXCEPTIONS.** The backlog tracks ONLY pending work — completed phases live in `git log` + `docs/plans/`. Skipping this step is FORBIDDEN.

## Read before every step — MANDATORY
**BEFORE STARTING ANY STEP (Design / Plan / Execute / Post-work), YOU MUST FULLY READ THIS FILE END TO END AND FOLLOW IT EXACTLY.** NO SKIMMING. NO ASSUMPTIONS FROM PRIOR SESSIONS. The cycle order, post-work order, skill checklists, and persistent project rules below are MANDATORY — not suggestions.

## Cycle — MANDATORY (mirror of root `CLAUDE.md`)
Each step runs in a FRESH session. At the end of every step, write the hand-off into the phase's `docs/handoff/<phase>.md` (see §"Hand-off file — MANDATORY") and commit it. The user runs `/clear`; the next session reads `docs/handoff/<phase>.md` to continue.

1. **Design** — `superpowers:brainstorming` → write `docs/plans/YYYY-MM-DD-<feature>-design.md` → handoff → `/clear`. The design MUST already draft BOTH specs of every touched feature — the manager-facing behaviour (every screen + EVERY possible outcome) AND the system changes — so nothing is invented later.
2. **Plan** — read `CLAUDE.md` + this file + the design + the skill checklists below IN MAIN CONTEXT. Then `superpowers:writing-plans` → write `docs/plans/YYYY-MM-DD-<feature>.md` → handoff → `/clear`. The plan MUST re-review both drafted specs ("what did we miss — is every possible result covered?") and make its FINAL task write/refresh the PAIR: `docs/<project>/<feature>.md` (manager, clean) + `docs/<project>/system/<feature>.md` (technical).
3. **Execute** — `superpowers:executing-plans` → handoff → `/clear`.
4. **Post-work** — clean session. See section below.

Subagents are FORBIDDEN in steps 1, 2, 3, and in every post-work step EXCEPT `/pr-review-toolkit:review-pr`. The whole cycle is a strict mandate, not a recommendation.

## Hand-off file — MANDATORY (mirror of CLAUDE.md §"Hand-off file")
Every phase's cross-session hand-off is its OWN file `docs/handoff/<phase>.md`, linked from the phase's backlog row below. **Each file is a COMPLETE, self-sufficient briefing (STRONG, never a thin stub)**: backlog + design/plan links; a 4-stage checklist (Design / Plan / Execute / Post-work, each with its commit hash); WHAT the phase is + LOCKED decisions; the SCOPE/files of the next step; a READ-FIRST list; GOTCHAS; a precise `NEXT:` (skill + deliverable path); and what is OUT of scope — rich enough that a fresh session needs only this file + the linked docs. A weak hand-off is a defect. Deepest detail lives in the linked docs.
- Start of every `/clear` session: FIRST open the phase's `docs/handoff/<phase>.md` (your task names the phase; if unsure, list `docs/handoff/`), read `NEXT:`, open the linked docs, then act.
- Create the file when work on a phase begins — whichever comes FIRST: the prior phase's Post-work seeds it, or you start its Design / pick it up; if it already exists, continue it (never a second). In the same step set the backlog-row Status cell to `NEXT: <next step> · hand-off: docs/handoff/<phase>.md` (add the row if missing, else update that cell); tick only done stages.
- End of EVERY step: rewrite the briefing for the next step (tick the stage + commit hash, refresh SCOPE/READ-FIRST/GOTCHAS/`NEXT:`), COMMIT the file. Also update the backlog-row Status cell to the new `NEXT: <step>` (keep the hand-off link) so row and file never drift. Post-work DELETES the file AND the backlog row, THEN: if a next / continuation phase exists, CREATE that phase's hand-off file (seeded from its design + backlog, `NEXT:` = its first undone stage); if NO next phase, create nothing.
- Write only what you have context for — tick a stage only if YOU did it, never invent progress. Grounded exception: at Post-work, seed the next phase's hand-off from its existing design + backlog (pointers + `NEXT:` only, no stage you did not do).
- Switch phases only after Post-work, OR earlier only if pausing breaks nothing (the parked file keeps its progress + a resume `NEXT:`).
- Deleting the file loses nothing — git + the design/plan docs are the archive.
Permitted edits to THIS file: add/update a phase's backlog row (with its hand-off link) through the cycle, delete it at Post-work — nothing else. `docs/handoff/` is freely editable. **These hand-off edits + commits are pre-authorized — every session does them AUTOMATICALLY at each step and NEVER asks the user.** Refs: `docs/handoff/<phase>.md` ↔ `CLAUDE.md` ↔ this file.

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
| ngrok-removal — delete the dead ngrok dev-tunnel (code/config/dep); dev domain stays sslip.io | NEXT: Post-work · hand-off: `docs/handoff/ngrok-removal.md` | `docs/plans/2026-06-27-ngrok-removal-design.md` | `docs/plans/2026-06-27-ngrok-removal.md` |

### potential

| Phase | Status | Design | Plan |
|---|---|---|---|

### ad_telegram (public lead capture — 3 phases, AD1→AD2→AD3)
| Phase | Status | Design | Plan |
|---|---|---|---|

### ad_whatsapp (WhatsApp ad intake — 3 phases, W1→W2→W3)
| Phase | Status | Design | Plan |
|---|---|---|---|
| W2 — WhatsApp webhook intake + migration 011 + parked + WA badge | scoped | `docs/plans/2026-05-31-ad-whatsapp-w2-webhook-intake-design.md` | — |
| W3 — reconciliation poller (chakrahq API safety net) | scoped | `docs/plans/2026-05-31-ad-whatsapp-w3-poller-design.md` | — |

### qa (assistant MCP tools platform — umbrella concept: `docs/plans/2026-06-11-assistant-mcp-platform-design.md`; per-phase design at each Design step; order after MCP1 = owner's choice)
| Phase | Status | Design | Plan |
|---|---|---|---|
| MCP2 — Обзвон report (`report_obzvon` + 📊 menu entry; needs its own report spec first) | concept | umbrella §Phase 2 | — |
| MCP3 — Training: PDF guidebook (flow map + per-screen pages, RU/UZ, rebuilt on deploy) + live demo cards (`show_demo_card`, `demo:` namespace, production renderers) | concept | umbrella §Phase 3 | — |
| MCP4 — Owner logs: `query_logs` owner-ONLY tool + code→human dictionary from logging-events + "All strings" (drift-locked) + forbidden-list in owner prompt + log retention | concept | umbrella §Phase 4 | — |
| MCP5 — Advisor rules (deterministic next-step rules over the fold, collected from owner) + dynamic ❓-tab badge (`❓ Помощник · 2🟠 1🟡`) | concept | umbrella §Phase 5 | — |
| MCP6 — Advisor quality (Claude critique of notes/sequences, BATCHED nightly — Agent SDK budget guard) | concept | umbrella §Phase 6 | — |

### infra
| Phase | Status | Design | Plan |
|---|---|---|---|
| SELFOPT — nightly self-optimization on a prod-clone (LAB), human PROD gate. FIRST build = Axis A only (logging-first + normalizer-brain testing: Langfuse + DeepEval/Opus 4.8 judge + GEPA). Code-health (Axis B = 100% code check) + product proposals (Axis C) + Splink identity-resolution parked in design §6. Build AFTER conduit is live. | concept | `docs/plans/2026-06-26-selfopt-design.md` | — |

### medtrack (medical conduit — SEPARATE projects `lab/` + `doctor/` (distinct entities) + `potential/` manager wiring; common machinery in `libs/`, no cross-project imports; re-sliced 2026-06-25 per design §0a)
Design doc = `docs/plans/2026-06-18-lab-system-unified-design.md` (cited as `design §X`); build spine = `docs/plans/2026-06-25-medtrack-conduit-reuse-plan.md` (cited as `reuse`). Each phase runs its OWN Design→Plan→Execute→Post-work; the FINAL Execute task of each writes its spec PAIR (manager + system) + adds the project to `SKILL_PROJECTS` + events-catalog + logging-events.

| Phase | Status | Design | Plan |
|---|---|---|---|
| LAB2c — dev parity + disk hygiene: remove the LAB2b dev video gate (`video_enabled` flag/branch/template/test «нафиг») + run a local `telegram-bot-api` container in dev like prod (Variant A: beside `uvicorn`+ngrok, `compose.dev.yaml`, `TELEGRAM_API_ID/HASH` + `LAB__BOT_API_BASE_URL=localhost:8081`, dev-bot `logOut`, folder-to-folder path bind-mount) + delete EVERY downloaded file regardless of type, dev AND prod (sweep ALL types under the server work dir, not just video; delete the server copy on the photo/PDF path too — safe, file_id in DB re-fetches via getFile) | NEXT: Plan · hand-off: `docs/handoff/lab2c-dev-parity.md` | `docs/plans/2026-06-27-lab2c-dev-parity-design.md` | — |
| LAB2d — УЗИ slotting brain (Tier-A, VIDEO routing only): KEY fix = teach `read_file` (`docs/libs/vision/document-reader.md`) to report the УЗИ REGION for a video (today only yes/no; operator is denied Read so it can't pick the slot) → operator already mandated to slot the specific type; + deterministic gate (`is_ultrasound` REQUIRED in `record_analysis` + `file_kind` threaded into slotting → reject when `is_ultrasound is not True`); + drop `is_form` gating on the raw VIDEO path (keep for DOCUMENTS). Documents already work. Closes the two LAB2b post-work slotting findings | designed | `docs/plans/2026-06-27-lab2d-uzi-slotting-brain-design.md` | — |
| TIER-B-POT — analysis reader in потенциальные (manager surface) — the ONLY new Tier-B phase (lab Tier-B already built end-to-end: brain + `record_analysis parameters` + `Slot.parameters` + `deviations()`; lab DISPLAY folds into LAB3). New trigger on manager file-drop → reuse the existing `read_file` brain (`document-reader.md`) → extract values + deviations → show manager + persist to `candidate_events`; budget guard (read-once/dedup, $200/mo Agent-SDK pool) + kill-switch | concept | `docs/plans/2026-06-27-tier-b-analysis-reader-design.md` (umbrella) | — |
| LAB3 — manager wiring 🧪: producer (passport vision, combined photo+date, send-to-lab), receive states (🟡/🟠/🔵/🟢/🔴 + deviations), reschedule/no-show via ✍️, Q&A (observers, native-reply, deliver), 💬 badge (3-row tab + list + card), board auto-cleanup, history via the normalizer | scoped | design §4 + §5 + §4.7a | — |
| MED-DOC — doctor conduit (NEW `doctor/` project; 1st+2nd, one role-aware brain): doctor groups + topics, record-response (4 outcomes/2 buckets), set-program-gate (DIF/flight), send-to-doctor (auto when all-ours / manager-confirm when external), auto-transitions (collected→doctor, verdict→close), verdict = text in ▸ (no circles), donor routing | scoped | design §13 (§13.1/§13.8a) | — |
| MED-TREAT — treatment + purchase-control: ✍️ activation (timing), money (SELF/REIMBURSE/PREPAY), anti-fraud flags, closing gate, after-treatment loop | scoped | design §13.7/§13.7d + `docs/libs/normalizer/purchase-control.md` | — |
| MED-OTHER — «Другое» (re-take / outside consult): finish §13.10.3 design first (Б/А money, consult, after-treatment, 2nd-doctor screens), then build | concept | design §13.10 (§13.10.3) | — |

## Persistent project rules (apply to every phase)
- **Claude budget (bot surfaces, since 2026-06-15)** — `claude -p` / Agent SDK usage (normalizer + QA assistant) bills from a SEPARATE **$200/mo credit (Max 20x, API rates)**, not the subscription weekly limit; exhaustion = bot's Claude features stop until monthly refresh (limit banners, no crash). Every phase that raises per-question token draw MUST account for this pool and check the Usage "Agent SDK" line after deploy (first check 2026-06-16). Mirror of `CLAUDE.md` § Claude budget.
- **Bilingual UI** — every trainee-facing string via `libs.i18n._t(ru, uz)`. Hardcoded Russian forbidden except for persisted enum values, log event names, exception messages, code comments. See `.claude/rules/templates.md`.
- **State persistence** — every per-user / per-session state lives in Redis. Bot restart MUST NOT lose any in-progress trainee flow. Only truly process-local state (asyncio.Task strong-reference sets, TTLCaches with acceptable post-restart cache miss) is allowed in memory.
- **100% behavioural log** — every manager action (button, text, LLM reply, popup, call) is captured centrally via `BehaviourLogMiddleware` and attributed to the manager (`manager_id` + pseudonym) AND the contact (`contact_id` from the opened-card session) in contextvars; new features inherit this, a drift-lock test is mandatory.
- **Spec style — TWO synced files per feature (`docs/<project>/`)** — every feature owns a PAIR: `docs/<project>/<feature>.md` (**MANAGER spec** — COMPLETE behaviour + EVERY possible outcome for a non-technical reader; STRICT-RULE banner, numbered sections, screen mock-ups in fences, RU/UZ tables; NO code/variable names/DB columns; **this is the source of the in-bot assistant's Skill**) AND `docs/<project>/system/<feature>.md` (**SYSTEM spec** — the living technical reference: screens↔files, data, flows, invariants, every branch/result). **`system/` is MANDATORY; ALL technical detail lives there ONLY; the flat level is clean manager prose ONLY — the assistant's Skills come from `docs/<project>/*.md` only (non-recursive), never `system/`.** Both are drafted in Design, re-reviewed in Plan ("what did we forget — all results covered?"), and finalized as the phase's FINAL task. One file = one feature; new feature → new pair, don't bloat an existing file. Templates: `docs/potential/list.md`, `docs/call/add-contact.md`. **Assistant delivery = Skills (not eager rules):** each manager spec is itself a self-contained `SKILL.md` (≤500 lines, no bundled files, frontmatter `description`); `setup_qa_assistant.sh` generates `qa-assistant/.claude/skills/<project>-<feature>/SKILL.md` from EVERY flat manager spec (never `system/`), plus a `specs-index` skill; generic loop over projects; `settings.json` denies Read/Bash and allows `Skill`; progressive disclosure (descriptions at start, body on demand). Mirror of `CLAUDE.md` § SPEC SYNC.
- **English skills + RU/UZ strings table (MANDATORY) — mirror of `CLAUDE.md` § ENGLISH SKILLS + RU/UZ STRINGS TABLE.** A MANAGER skill is written ENTIRELY in English — prose AND screen mock-ups (English placeholders; sample names transliterated; dates in English form, e.g. `🌙 25 May · in 5 days`); on-screen labels are referenced in prose by emoji + an English word (`🟢 Started`). **EVERY Russian/Uzbek on-screen string lives ONLY in a per-skill `## All strings (RU / UZ)` table** (grouped: buttons / popups / prompts / card-line formats) PLUS any `| State | RU | UZ |` format tables, **Uzbek VERBATIM from the rendering code** (`_t(ru=…, uz=…)` in `templates/*.py`, `weekday.py`, `relative_date.py`) — NEVER invented; grep the feature's `_t` pairs first (this also catches drift — e.g. a wrong label `🟢 Пришла`→`🟢 Сдала`, wrong UZ `Oylik`→`Hayz`). **ONE STRING = ONE TABLE per skill**: a string lives EITHER in "All strings" OR in a sole-source `| State | RU | UZ |` format table — NEVER in both; condition/logic tables (button colours, popup triggers, dispatch) reference strings by emoji + English meaning, never by an RU/UZ copy (duplicates are the prime drift source — the 8 real drifts of 2026-06-10 all sat in duplicates while the canonical tables were correct). **NO Russian anywhere outside those RU/UZ tables** (not in prose, not in mock-ups); the only Cyrillic allowed outside is a code-literal label identical in both languages (e.g. `ИМТ`). Emoji-only buttons (`[🆕]`, `[1][2][3]`, `[🌙💊]`) + sample data (names/cities) carry no language. Build/refresh the table from code at the spec-finalize FINAL task of Execute AND whenever authoring/splitting any manager skill; ≤ 500 lines (split, never trim into `system/`); `system/` twins stay English. **WHY:** the manager never reads the skill; the in-bot assistant reads it and answers in the manager's language by pulling the RU **or** UZ form from the table — an all-English skeleton means Russian can never leak into an Uzbek answer (the assistant's `docs/qa/system/assistant-claude.md` carries the matching runtime rule). **ENFORCED by drift-lock tests** (`tests/libs/docs/`): Cyrillic outside the RU/UZ tables (loose pair lines only inside "All strings"), a missing STRICT-RULE banner, or a body-table string duplicated inside "All strings" each FAIL the suite. Coverage: `docs/potential/` + `docs/call/` (locks parametrize over `SKILL_PROJECTS` in `tests/libs/docs/`) — a newly migrated project is ADDED to that tuple in the same phase. SUPERSEDES the former "RU mock-up + `Text buttons (RU / UZ)` line + pair every string ≥ once inline" rule.
