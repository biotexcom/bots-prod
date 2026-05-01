# Development Plan
All content in this file MUST be in English.
## 1. Rules
### 1.1 Spec files = business logic (MANDATORY)
Files in `docs/call/`, `docs/potential/`, `docs/visa/` describe **business logic**, not code. Single source of truth for business rules (button texts, colors, statuses, timers, streak thresholds, disposition effects, events payloads, card modes).
- **After every phase:** update specs to match implementation. Delete outdated, add new behavior
- **In every phase plan:** last task MUST list which `docs/*/` files to create, update, merge, or delete
- A phase is NOT complete until specs match the code
- **Specs must cover 100% of business logic** — every button, text, state, event payload, transition. If a behavior is in code but not in specs — spec is wrong, fix it. If a spec describes a behavior that's not in code — code is wrong, fix it.
- **Spec consolidation is valid:** if implementation proves two spec files overlap — merge. If a file grew too big — split. Goal is clarity, not preserving original file set.
### 1.2 Phase ↔ Rules sync (MANDATORY)
When adding a new phase, specify which `.claude/rules/*.md` and `CLAUDE.md` sections need updating after implementation. List exact files and what changes.
### 1.3 Language (MANDATORY)
All rules, plans, phase descriptions, and comments in this file — English only.
## 2. Plan writing
### 2.1 Skill checklist BEFORE writing plan
Read each global skill **in full** (SKILL.md + all references/), ONE BY ONE, **in the main context** using Read tool. After reading each — check the plan idea against it. Then move to next skill. 1M context fits everything. Skipping is **not allowed**. **Never delegate skill reading to subagents** — subagents summarize and lose details. You must read every file yourself.
Skills to read before writing:
1. `~/.claude/skills/python-design-patterns/SKILL.md` — patterns, SOLID, no God classes
2. `~/.claude/skills/python-performance/SKILL.md` — data structures, no O(n²), caching
3. `~/.claude/skills/postgres-patterns/SKILL.md` — asyncpg CRUD, Pool DI, indexes, data types, N+1, batch inserts, Docker Postgres, testing
4. `~/.claude/skills/python-layered-architecture/SKILL.md` — layers, imports direction, placement
5. `~/.claude/skills/python-idioms/SKILL.md` — anti-patterns, modern syntax
6. `~/.claude/skills/async-python-patterns/SKILL.md` — fire-and-forget, blocking, cancellation
7. `~/.claude/skills/error-handling-patterns/SKILL.md` — bare except, swallowed errors
8. `~/.claude/skills/fastapi-patterns/SKILL.md` — DishkaRoute, FromDishka, response_model+from_attributes, auth via dishka_container, error codes
9. `~/.claude/skills/docker-patterns/SKILL.md` — Dockerfile, compose, volumes, lifecycle, logging, security hardening, multi-stage builds
10. `~/.claude/skills/docker-networking-images/SKILL.md` — bridge/host networks, DNS, healthchecks, ready-to-use compose snippets (postgres, redis, caddy)
11. `~/.claude/skills/redis-patterns/SKILL.md` — redis-py async, data structures, caching, error handling, Docker Redis, testing
12. `~/.claude/skills/telegram-features/SKILL.md` — Bot API 7.0–9.6 + aiogram 3.x: handlers, middleware vs filter order, FSM strategies, keyboards (colored buttons 9.4), forum topics (private chats 9.3/9.4), callback_data 64-byte limit, `sendMessageDraft` streaming (9.5), error matrix (`TelegramBadRequest`/`TelegramNotFound`/`TelegramForbiddenError`/`TelegramRetryAfter`), webhook setup (secret_token, allowed_updates opt-in), Mini App initData HMAC, rate limits, version gates, alt libs (Hydrogram for file >20MB). Also 22 references/ for deep dives (forum-topics, text-streaming, mini-apps, error-handling, webhooks, etc.)
### 2.2 Plan review AFTER writing, BEFORE implementation
Read remaining skills one by one **in the main context** (no subagents). After each — re-check the plan, report issues, fix:
1. `~/.claude/skills/structured-logging/SKILL.md` — log levels, PII, event names
2. `~/.claude/skills/tighten-types/SKILL.md` — loose types, missing annotations
3. `~/.claude/skills/try-except/SKILL.md` — broad except, by-catch risk
4. `~/.claude/skills/pre-mortem/SKILL.md` — fragile spots, implicit assumptions
5. `~/.claude/skills/python-testing-strategies/SKILL.md` — missing test cases
6. `~/.claude/skills/test-quality/SKILL.md` — untested edge cases, mutation gaps
## 3. Workflow
### 3.1 Development cycle (MANDATORY)
1. **Brainstorm** — `superpowers:brainstorming` when task is unclear or involves architecture
2. **Plan** — `superpowers:writing-plans` for implementation plan with TDD steps
3. **Review plan** — read skills per 2.1 and 2.2 above
4. **Execute** — implement tasks from plan directly in main context. No subagents for plan writing or execution — they lose context and skip details. Read the plan, execute step by step, run tests after each task
5. **Post-work** — mandatory sequence below
6. **/clear** between phases — previous phase context is noise
### 3.1a Git workflow (MANDATORY)
- **`master`** — development branch. All work happens here
- **`main`** — production branch. Deploy via `git merge master` into `main` then push
- Never commit directly to `main`. Always develop on `master`, merge to `main` when ready to deploy
### 3.1b Test scope (MANDATORY)
- **Default:** `pytest tests/call_bot/ tests/libs/ tests/potential/` (~15s)
- **Full suite:** `pytest tests/` (identical after S4c single-bot collapse)
### 3.2 Post-work sequence — STRICTLY SEQUENTIAL (MANDATORY — never skip, never reorder, never parallel)
Execute each command in the exact numbered order. Wait for the previous command to finish + fix its findings before starting the next. No parallel execution of the numbered steps themselves.

**Subagent rule:** steps 1, 2, 3, 5, 6 MUST run in the main context — NO subagent delegation (main context knows project conventions; subagents summarize and lose details). Step 4 is the ONLY exception — subagents are REQUIRED there because review requires independent evaluation, and the main context cannot give a fresh look at code it just wrote (confirmation bias).

1. `/lint` — ruff + mypy + PyCharm diagnostics, fix all issues — main context only — THEN proceed
2. `/test-quality` — hypothesis + manual mutation analysis — main context only — THEN proceed
3. `/audit` — complexity, dead code, security, typing, error handling — main context only — THEN proceed
4. `/pr-review-toolkit:review-pr` — **subagents REQUIRED** (the only step where they're allowed). Review needs independent evaluation — fresh context catches the confirmation bias that the author cannot. Each agent does ONE pass (code-review / simplifier / silent-failure / type-design / comment / test-coverage) on the full `main..HEAD` diff. Parallel OK — they don't share state. If the tool is unavailable, fall back to manual 6-pass review in main context. Fix every finding — THEN proceed.
5. `/commit` — commit the result — main context only — THEN proceed
6. `/progress` — update PROGRESS.md — main context only
## 4. Pending phases
### call_bot
Completed phases: see `docs/plans/` + `PROGRESS.md` + `git log --oneline`.
#### Phase 83: Add new SIP cause codes + retry card for FAIL/31, FAIL/41 + auto-trash for FAIL/65
**Context:** current code treats `(FAIL, 41)` as "💔 Звонок оборвался" in `_NO_CALL_COMBOS` — no retry button. In reality the Uzbek carrier's auto-response is "номер временно не может быть вызван" (temporary, may come back). Manager Sevinch (telegram_id=8494534813) repeatedly hit this on phone +998771032392 and asked for a retry. Code needs alignment with actual carrier semantics.
1. **Add new SIP cause codes to `_KNOWN_COMBOS`** in `call_bot/api/routes/call_end.py` — add `("FAIL", 31)` (`normal_unspecified`) and `("FAIL", 65)` (`reject_unimplemented`) seen in production. Currently trigger `unknown_call_combo` error log. Add to known combos to stop error spam.
2. **FAIL/65 → auto-trash without disposition** — carrier rejected, unreachable via Unitalk. Card text: "🚫 Номер заблокирован оператором" / "🚫 Raqam bloklangan". Auto `move_to_trash(contact_id, trash_reason="blocked_by_carrier")` in webhook handler (same pattern as WRONG_PHONE in `call_service.py`). No disposition buttons shown.
3. **FAIL/31, FAIL/41 → show retry card** — temporary errors, number may come back. **Remove `("FAIL", 41)` from `_NO_CALL_COMBOS` in `render_card.py`** (currently hides the 📞 button). In `_RESULT_BY_COMBO` (`contact_card.py`) add separate entries with different texts:
   - **`("FAIL", 41)`** → exact carrier voice text: "📵 Номер временно не может быть вызван" / "📵 Raqam vaqtincha chaqirib bo'lmaydi" (new template `call_result_temporarily_unreachable`). Matches what the Uzbek mobile operator tells the caller.
   - **`("FAIL", 31)`** → generic temporary error text: "⚠️ Ошибка сети, попробуйте позже" / "⚠️ Tarmoq xatosi, keyinroq qayta urining" (new template `call_result_network_error`). Normal-unspecified cause, no specific operator message.
   
   Both show 📞 Call button to retry. No auto-trash. Replace the existing `call_result_dropped` usage for `(FAIL, 41)` (current text "💔 Звонок оборвался" is misleading — the call didn't drop, the carrier refused routing because the subscriber is temporarily unreachable).
4. **Update `dead_number_detected` warning log** in `call_end.py:68` — narrow to `(FAIL, 1)` only. Remove `(FAIL, 41)` from the set since it's no longer "dead number"-class.
5. **FAIL/1 → already handled** — `call_service.py` moves to trash as `dead_number` on WRONG_PHONE error.
6. **Tests (MANDATORY)** — add test cases in `tests/call_bot/api/routes/test_call_end.py` covering all four combos: FAIL/31 renders retry card + 📞, FAIL/41 renders retry card + 📞 with new text, FAIL/65 auto-trashes the contact, unknown cause still logs `unknown_call_combo`. Add render tests in `tests/call_bot/features/trainee/test_render.py` verifying `_NO_CALL_COMBOS` and `_RESULT_BY_COMBO` entries.
7. **Update specs and rules (MANDATORY — part of phase completion per rule 1.1)**
   - `docs/call/trainee/call.md` — update the call-result-state table: (FAIL, 41) text changes from "💔 Звонок оборвался" to "📵 Номер временно не может быть вызван" + note that 📞 retry button is now shown. Add (FAIL, 31) with same behavior. Add (FAIL, 65) with auto-trash "🚫 Номер заблокирован оператором".
   - `docs/call/rules.md` — update error-handling section if it enumerates cause codes.
   - `.claude/rules/unitalk-api.md` — update the "Call states in `api/history/get`" table with the new FAIL/31 and FAIL/65 rows. Revise the note on "Cause code reliability" since FAIL/41 is NOT a dead number — document correct carrier semantics (temporary unroutable vs permanent rejection).
   - `.claude/rules/handlers.md` §15 — add a note about `_NO_CALL_COMBOS` change (FAIL/41 now permits retry).
### potential
Completed phases (S1a–S12): see `CLAUDE.md` per-phase done bullets, `PROGRESS.md` per-phase outcomes, and `docs/plans/` for implementation plans + `git log --oneline`. New pipeline package `potential/` alongside `call_bot/`. Full architecture: `docs/potential/architecture.md`. Business specs: `docs/potential/*.md`.

**Pending:** Phase S13 (см. ниже).

<!-- Phase S13 PENDING 2026-04-30 — added on the same day as the S12 partial ship; cleanup of the legacy reason_*/description_*/doctor_note_*/added_description_* keys that S12 keeps as additive backward-compat -->
#### Phase S13 (PENDING 2026-04-30): legacy `reason_*` / `description_*` / `doctor_note_*` / `added_description_*` cleanup

**Context:** Phase S12 (T1-T7 shipped 2026-04-30) added 4 new payload keys (`short_ru` / `short_uz` / `full_ru` / `full_uz`) to every LLM-bearing event payload alongside the legacy keys (`reason_ru` / `reason_uz` for `period`/`other`/`finale`/`archive`/`callback`; `description_ru`/`description_uz` for `track_c.save_waiting_other` + `analyses.record_verdict_treatment`'s ACTION_SCHEDULED sub-event; `doctor_note_ru`/`doctor_note_uz` for `analyses.record_verdict_treatment` + `record_verdict_rejected`'s ANALYSIS_RESULT sub-event; `added_description_ru`/`added_description_uz` for `analyses.prolong_treatment`). The legacy keys are written redundantly for one cycle so existing readers continue to work and old events in `candidate_events` (S3-S11 vintage) keep rendering. Phase S13 drops the legacy keys.

**Goal:** Remove every legacy bilingual payload key + the `@deprecated` `reason_ru`/`reason_uz` properties on `NormalizedResult` model, after migrating all readers to the new `short_*`/`full_*` keys with a graceful fallback chain for legacy events.

**Workflow BEFORE writing code:**
1. **Skip brainstorm** — scope mechanical, no design decisions.
2. **Read 4 skills** (subset of §2.1 — only what touches the cleanup): `python-design-patterns`, `python-layered-architecture`, `python-idioms`, `error-handling-patterns`.
3. **Pre-mortem** — explicit:
   - **PM-S13-1**: Old `candidate_events` rows still have ONLY legacy keys (`reason_ru`/`reason_uz` etc.), no `short_*`/`full_*`. Reader must check both. Mitigation: every reader site applies graceful fallback chain `payload.get("short_ru") or payload.get("reason_ru") or payload.get("description_ru") or ""` — order matters (newest key first).
   - **PM-S13-2**: A future `S12` consumer-callsite (T8+ work) might write `full_ru` ≠ legacy mapping. Once S13 drops `reason_*`, no place needs the alias. Mitigation: drift-lock test source-greps services for legacy key writes and asserts 0.
   - **PM-S13-3**: `NormalizedResult.reason_ru`/`reason_uz` `@deprecated` properties are referenced in tests via `.reason_ru` access (some tests still use the alias). Removal of the property breaks those tests. Mitigation: source-grep tests for `.reason_ru`/`.reason_uz` access, migrate to `.short_ru`/`.short_uz`.

**Scope (mechanical):**
1. **Migrate ~30 reader sites** that read `payload.get("reason_ru")` / `payload["reason_ru"]` / `payload.get("description_ru")` / `payload.get("doctor_note_ru")` / `payload.get("added_description_ru")` to use a graceful fallback chain. New helper `payload_field(payload, "ru")` in `potential/services/_payload.py` that walks `["short_ru", "reason_ru", "description_ru", "doctor_note_ru", "added_description_ru"]` until non-empty. Same for `_uz`. Files affected (current grep):
   - `potential/services/track_state/other.py:144-145` — Track C closed-state reason resolution.
   - `potential/features/potential_pipeline/render/callback_confirm.py:74-82` — return-to-queue confirmation.
   - `potential/features/potential_pipeline/handlers/archive/archive_flow.py:225-226` — archive flow legacy display.
   - `potential/features/potential_pipeline/handlers/archive/auto_criteria.py:130-131` — final-reason re-write.
   - `potential/features/potential_pipeline/handlers/callback/return_flow.py:276-277` — suggestion display.
   - Any other `.get("reason_ru")` / `.get("description_ru")` / `.get("doctor_note_ru")` / `.get("added_description_ru")` site found by source-grep at the start of the phase.
2. **Drop legacy keys from service writes** — 6 service files (`period_service`, `analysis_service`, `other_service`, `finale_service`, `archive_service`, `callback_service`): remove every `"reason_ru": ...` / `"reason_uz": ...` / `"description_ru": ...` / `"description_uz": ...` / `"doctor_note_ru": ...` / `"doctor_note_uz": ...` / `"added_description_ru": ...` / `"added_description_uz": ...` line from payload dicts. Keep ONLY `short_*` / `full_*` (+ track-specific keys like `kind`/`end_date`/`new_end_date`/`reason_code`/`verdict` that are NOT bilingual text).
3. **Drop `@deprecated` properties** from `potential/models/llm.py:NormalizedResult`. The two property blocks (8 lines + the `from warnings import deprecated` import) go.
4. **Drop legacy parameter names from service Protocols** — keep `short_ru`/`short_uz`/`full_ru`/`full_uz` only. Rename the existing `reason_ru` / `description_ru` etc. params to `short_ru` (or delete + replace). `period_service.cancel_waiting_period(reason_ru=, reason_uz=)` → `cancel_waiting_period(short_ru=, short_uz=, full_ru=, full_uz=)`. Same for the other 9 Protocols.
5. **Update consumer callsites** — 12 flow files in `handlers/track_*/`, `handlers/finale/`, `handlers/archive/`, `handlers/callback/` change `reason_ru=ctx.reason_ru` to `short_ru=ctx.short_ru, full_ru=ctx.full_ru`. Drop `ctx.reason_ru` / `ctx.reason_uz` reads (use `ctx.short_*` directly).
6. **Drop `SaveContext.reason_ru`/`reason_uz`** in `libs/flows/text_input_llm.py`. Only `short_*` + `full_*` remain. `build_save_context` reads only the new FSM keys.

**Drift-locks:**
- **DL-S13-1**: `tests/potential/services/test_drift_locks_s13.py` — source-grep all 6 service files for `"reason_ru"` / `"reason_uz"` / `"description_ru"` / `"description_uz"` / `"doctor_note_ru"` / `"doctor_note_uz"` / `"added_description_ru"` / `"added_description_uz"` ⇒ assert 0 matches.
- **DL-S13-2**: Same source-grep against handler `handlers/**/*.py` ⇒ assert 0 matches.
- **DL-S13-3**: `tests/potential/models/test_llm.py` — assert `hasattr(NormalizedResult, "reason_ru")` is False.
- **DL-S13-4**: `tests/potential/scenarios/test_legacy_payload_read.py` — Hypothesis: arbitrary legacy event row (only `reason_ru`/`reason_uz` populated) → reader returns the right text via fallback chain.

**Service tests:** every service test from S12 (`test_period_service.py` / `test_analysis_service.py` / `test_other_service.py` / `test_finale_service_mark_not_joined.py`) updates payload-equality assertions to expect ONLY 4 bilingual keys (`short_ru`/`short_uz`/`full_ru`/`full_uz`).

**Update specs and rules (MANDATORY — part of phase completion per rule 1.1):**
- `docs/potential/llm-normalization.md` — update §16 Status section: mark S13 cleanup applied; legacy keys gone.
- `docs/potential/architecture.md` — note in §14.4 / §22 that the bilingual payload keys are exactly `short_ru/short_uz/full_ru/full_uz` (no legacy aliases).
- `.claude/rules/handlers.md §37` — drop the `reason_*`/`description_*` mention from the consumer-flow recipe; consumer passes `short_*`+`full_*` only.
- `CLAUDE.md` — append "S13 DONE" bullet.
- This file (development-plan.md) — move S13 to DONE-list; bump done range to "S1a–S13 DONE".

**Post-work:** standard cycle (`/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` (or manual 6-pass) → `/commit` → `/progress`).

**Estimated effort:** ~4 hours mechanical work (no design decisions). Cannot run before S12 T8-T34 completes — until consumers pass real `full_*` (post-T8), the `reason_*` legacy mapping is the only thing populating `short_*` and `full_*` in payload. Drop too early ⇒ `full_*` becomes empty for new events.

---

### Phase S13 — additional scope: full text rendering on the main card (added 2026-05-01)

**Context (manual UAT 2026-05-01):** S12 T12-T16 was shipped as "minimum viable" — track-line wrapped in `<blockquote>`, `parse_mode="HTML"`, emoji palette migrated. **What was NOT implemented** and is required by `docs/potential/main-card.md`: the `«short»` quoted summary inside the track-line, AND the `<blockquote expandable>Подробнее... ▾</blockquote>` block carrying `full_ru`/`full_uz` from the latest event in the chain. Trainee writes a 200-character treatment-prolongation note → it lands in `payload["full_ru"]` correctly (verified via SQL `SELECT id, payload->'full_ru' FROM candidate_events`) but is invisible on the main card. To see the text the trainee currently has to open `[📜 История]` or drill into the sub-card. This blocks the S12 UAT (T36) — fix as part of S13.

**Goal:** Make the trainee see her full prolongation/cancel/verdict text on the main card without leaving the card view. Per spec §1.3 + §4.

**Scope (3 mechanical items per the post-UAT review of `track_b_line.py:_build_treatment_active_line`, `main_card.py:_build_mode_body`, `services/track_state/analysis.py:compute_track_b`):**

1. **`track_b_line.py:_build_treatment_active_line`** (and the parallel `_build_treatment_active_line` for Track A coke + Track C other if applicable) — read `state.treatment_description_ru` / `state.treatment_description_uz` and embed via `«…»` quotes per spec §4: `🤒 «нужен терапевт» · до 14 июня (ещё 44 дня)`. Picking ru vs uz is `_lang_var` driven. When the description field is empty (e.g. legacy event without LLM normalization), fall back silently to the `🤒 Лечится до DD.MM` shape.

2. **`main_card.py:_build_mode_body`** — after each `<blockquote>{track_line}</blockquote>` emit a SECOND `<blockquote expandable>{full_text}</blockquote>` block when the track has a `full_ru`/`full_uz` payload (gated by `card.events`). Concretely: walk `card.events` in reverse, find the last event of the relevant `event_type` for the track (`action_extended` → for prolong; `action_scheduled[kind=treatment]` → for treatment_set; `action_cancelled` → for closed states), pull `payload["full_ru"]` (with PM-S12-3 fallback chain through `reason_ru` / `description_ru` / `added_description_ru` / `doctor_note_ru` / `short_ru`), HTML-escape and embed. Telegram Bot API ≥7.10 supports `<blockquote expandable>` natively; older clients render as plain blockquote (acceptable degradation per PM-S12-16).

3. **`services/track_state/analysis.py:compute_track_b`** — already concatenates `description_ru` + `\n+ {added_description_ru}` into `treatment_description_ru` (line 188-189). Extend to also fold the matching `short_ru`/`full_ru` keys: new fields on `AnalysisTrackState` — `treatment_short_ru`, `treatment_short_uz`, `treatment_full_ru`, `treatment_full_uz`. The `short_*` are what `_build_treatment_active_line` puts in `«…»` quotes (item 1); the `full_*` are what `main_card.py` emits as expandable (item 2). Apply graceful fallback: `payload.get("short_ru") or payload.get("description_ru") or payload.get("doctor_note_ru") or ""` per PM-S12-3. Same for Track A `compute_track_a` (cancel/stop reasons) + Track C `compute_track_c` (other description).

**Tests (TDD, mandatory):**
- `test_track_b_line.py::test_treatment_active_line_includes_short_in_quotes` — given `AnalysisTrackState(treatment_short_ru="нужен терапевт")` → assert line contains `«нужен терапевт»`.
- `test_track_b_line.py::test_treatment_active_line_falls_back_when_short_empty` — empty short → assert legacy shape `🤒 Лечится до DD.MM`.
- `test_main_card_render.py::test_treatment_active_emits_expandable_block_when_full_present` — card with last `action_extended.payload.full_ru="long text"` → assert text contains `<blockquote expandable>` with `long text` HTML-escaped inside.
- `test_main_card_render.py::test_no_expandable_when_full_text_empty` — card with empty `full_ru` and empty `description_ru` → no `<blockquote expandable>` emitted (only the regular `<blockquote>` with the state line).
- `test_main_card_render.py::test_expandable_html_escapes_user_content` — `full_ru = "A & <b>"` → emits `&amp; &lt;b&gt;`, no raw `<b>`.
- `test_compute_track_b.py::test_treatment_full_ru_populated_from_payload_chain` — Hypothesis: any combination of `(short_ru, description_ru, full_ru, doctor_note_ru)` payload → assert `treatment_full_ru` reads the highest-priority non-empty key per PM-S12-3 fallback order.
- `test_compute_track_b.py::test_action_extended_appends_full_text_with_separator` — base `treatment_full_ru="A"` + later `action_extended.full_ru="B"` → assert `"A\n+ B"`.

**Drift-locks (extend existing S12 set):**
- `tests/.../test_drift_locks_s12.py` — add `test_main_card_emits_expandable_when_full_text_present` (checks the `<blockquote expandable>` appears for a card with non-empty `full_ru` payload key).

**Update specs and rules (MANDATORY — part of phase completion per rule 1.1):**
- `docs/potential/main-card.md` — already authoritative; mark Phase S13 expandable block as applied at completion.
- `.claude/rules/templates.md §11` — add note that `«short»` quotes go in track-line, `full_*` goes in `<blockquote expandable>` after the line.

**Post-work:** standard cycle.

**Estimated effort:** ~6 hours TDD work. Independent from the legacy-cleanup section above — can be tackled in either order, but ordering them as `legacy cleanup → expandable render` is recommended since the expandable code reads `full_*` only and assumes the legacy aliases are gone.

---

### Phase S13 — additional scope: compound flow save returns to MAIN card, not sub-card (added 2026-05-01, manual UAT bug)

**Context (manual UAT 2026-05-01):** in compound flows (text → date → save), after the calendar pick the bot re-renders the **sub-card** instead of the **main card**. This conflates the SAVE-path with the CANCEL-path: both end up at the sub-card. Trainee finishes a treatment-prolong, expects to see the updated main card with the new state line + (post-S13-expandable) full text — instead lands back on the same sub-card with `[Вылечилась]/[Продлить]/[Не лечилась]` buttons, looking identical to before save except for the date.

**Spec:** `docs/potential/main-card.md` "save → main card; cancel → sub-card". Sub-card is a transient editing surface; once the trainee confirms a state change (text + date saved as event), the surface should drop back to the canonical main card view.

**Goal:** in every compound 2-stage flow, after the stage 2 SAVE write, render the MAIN card (`fire_and_forget_card_render` / `render_main_card`). CANCEL handlers stay on the sub-card (`fire_and_forget_sub_*_render`).

**Scope (3 file fixes):**

1. **`potential/features/potential_pipeline/handlers/track_b/treatment_prolong_flow.py:stage2_calendar_step`** — after `prolonger.prolong_treatment(...)`, replace `fire_and_forget_sub_treatment_render(bot, telegram_id, contact=card2.contact, state=card2.track_b, msg_id=...)` with `fire_and_forget_card_render(bot, telegram_id, card2, msg_id=..., webapp_url=...)`. Stage 2 CANCEL stays on sub-treatment. Settings dep needs to be added to the handler signature for `webapp_url`.

2. **`potential/features/potential_pipeline/handlers/track_c/other_end_date_picker.py:stage2_calendar_step`** — same fix: post-`saver.save_waiting_other(...)` render the main card via `fire_and_forget_card_render(...)` (currently this one already calls `fire_and_forget_card_render` per audit — verify; if not, fix).

3. **`potential/features/potential_pipeline/handlers/track_b/verdict_treatment_flow.py:stage2_calendar_step`** — currently already renders main card after `recorder.record_verdict_treatment(...)`; verify (this one was correct from the start).

**Tests (TDD, mandatory):**
- `test_treatment_prolong_flow.py::test_stage2_save_renders_main_card_not_sub_treatment` — after a successful calendar pick, assert `fire_and_forget_card_render` was called and `fire_and_forget_sub_treatment_render` was NOT called.
- `test_treatment_prolong_flow.py::test_stage2_cancel_stays_on_sub_treatment` — CANCEL on `waiting_end_date` state, assert `fire_and_forget_sub_treatment_render` was called and `fire_and_forget_card_render` was NOT.
- Mirror tests for `other_end_date_picker.py` (stage 2 SAVE → main; stage 2 CANCEL → main card per other-flow.md, which is unique because Track C entry's cancel goes to main, not sub).

**Update specs and rules:**
- `.claude/rules/handlers.md §38` — add explicit clause: «Compound flow stage 2 SAVE renders MAIN card; stage 2 CANCEL renders the source sub-card (or main card for Track C entry).»

**Estimated effort:** ~1.5 hours (3-file change + 4 tests).

**Persistent rules that survive S9 (still apply to any future phase):**

**State persistence rule (MANDATORY):** every piece of per-user / per-session state (FSM data, flow-in-progress data, session fields, caches with semantic meaning, locks, counters) lives in Redis. Zero in-memory module-level dicts or sets holding user data. Bot restart must NOT lose any in-progress trainee flow. aiogram FSM uses `RedisStorage`; custom state uses `Redis` Hash/String keys with explicit key schemas. Only truly transient process-local state is allowed in memory: `asyncio.Task` strong-reference sets (`_pending: set[Task]` with `add_done_callback(set.discard)`) and TTLCaches where the cache miss is acceptable post-restart (e.g. denied-user lookup cache).

**Bilingual UI rule (MANDATORY):** every UI-text the trainee sees — topic titles, message bodies, button labels, placeholders, popups, hints, auto-criteria suggestions — MUST go through `libs.i18n._t(ru, uz)`. The language is picked from `_lang_var` ContextVar (set by `LangMiddleware` from `event.from_user.language_code`, default `ru`). Hardcoded Russian strings in `potential/` are forbidden except: persisted values (event_type, reason_code, FilterCategory — stability rule PM-1), log event names (snake_case), exception messages, code comments/docstrings. Existing enum values (City, BloodType) use the `_city_display()`/`_blood_type_display()` helpers in `libs/i18n.py`. Every templates file MUST have at least one test that asserts the UZ branch via `_lang_var.set("uz")`. See `docs/potential/architecture.md §0` for full details.
