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
All phases S1a–S9 DONE. New pipeline package `potential/` alongside `call_bot/`. Full architecture: `docs/potential/architecture.md`. Business specs: `docs/potential/*.md`. See `CLAUDE.md` for the per-phase done summary and `docs/plans/` for implementation plans.

#### Phase S10: Restore card-context after compound-flow SAVE — close pre-existing "Сессия истекла" bug across all PotCard actions

**Workflow BEFORE writing code (MANDATORY per `CLAUDE.md` §"Development workflow" + this file §3.1):**
1. **Brainstorm** if scope changes from below (`superpowers:brainstorming`).
2. **Write implementation plan** at `docs/plans/2026-04-27-phase-s10.md` using `superpowers:writing-plans` skill format. The high-level spec below is the INPUT to the plan, not the plan itself.
3. **Read 14 skills in main context** per §2.1 + §2.2 below — same skip set as S9 (skip `fastapi-patterns`, `docker-patterns`, `docker-networking-images`; this phase is also test+infrastructure-heavy). Update plan in-place after each skill read.
4. **Pre-mortem (PM-S10-N entries)** — at minimum cover: (a) FSM-clear race vs background render — the SAVE re-renders the main card via `fire_and_forget_card_render` AFTER `state.clear()`; if subsequent click arrives before the render finishes, contact_id source must already be consistent; (b) tests-doubles drift — `RedisPotentialSession` mock in `tests/potential/conftest.py` must expose the new field; (c) bot restart between SAVE and next click — Redis state must survive (TTL ≥ 7 days like FSM); (d) tab switch obzvon ↔ potential during compound flow — switching to obzvon must NOT clobber the potential's `current_contact_id`; (e) cross-trainee leakage — current_contact_id is per-trainee (key includes `tid`).
5. **Execute** — main context only, no subagents per `CLAUDE.md` post-work rule.
6. **Post-work cycle** — standard sequence at the end of this entry.

**Closes:** pre-existing bug found during S9 manual UAT 2026-04-27 — clicking ANY `PotCard` action button (`📜 История`, `🌙 Месячные`, `🔬 Анализы`, `💭 Другое`, `🏁 Финал`, `🗑 В архив`, `↩️ Возврат в обзвон`) AFTER a successful compound-flow SAVE shows the popup `⚠ Сессия истекла, начни заново` instead of dispatching the click. Reproduction:
1. Open contact «Б Анализы сданы (вердикт)» (id=79) in 💎 Потенциальные.
2. Click `📋 Анализы` → click `💊 Назначено лечение` → type description → ✅ → pick end date → save.
3. Card re-renders showing `Лечится до DD.MM.YYYY`.
4. Click `📜 История` (or any other main-card action button).
5. **Bug:** popup `⚠ Сессия истекла`, no navigation. **Expected:** history sub-card opens.

**Root cause:** `PotCard` callback (`prefix="c"`, `callbacks.py:72`) carries ONLY the `action: CardAction` field — no `contact_id`. Every `PotCard` handler reads `contact_id` from `await state.get_data()`. After 21 SAVE / cancel / picker handlers across `potential/features/potential_pipeline/handlers/**` call `await state.clear()` (verified `grep -rn "state.clear()" potential/features/potential_pipeline/handlers/ | wc -l` → 21), the FSM data is wiped → next `PotCard` click finds `contact_id=None` → `popup_session_expired()`. Affected flows: verdict_treatment, verdict_rejected, treatment_prolong, treatment_cancel, analyses_cancel, period_cancel, coke_stop, archive_flow, return_flow (callback), finale_not_joined, finale_joined, other_text, other_cancel, other_complete, plus 6 date pickers (period_waiting / period_reschedule / coke_start / analyses_picker / analyses_reschedule / treatment_retake / other_end_date / other_reschedule).

**Architectural decision (DOCUMENT in `docs/potential/architecture.md` §20 + `.claude/rules/handlers.md` §32):** persist `current_contact_id` in `RedisPotentialSession` (per-trainee Redis hash) instead of FSM data. Aligns with the **State persistence rule** below — "every piece of per-user / per-session state lives in Redis... Bot restart must NOT lose any in-progress trainee flow." Today `contact_id` lives in FSM, which IS Redis-backed via `RedisStorage` with `state_ttl=7d`, but is wiped by `state.clear()` — semantically a flow boundary, NOT a card-view boundary. `current_contact_id` is a card-view boundary, set on `PotListOpen` and cleared only on `PotCard.BACK_TO_LIST` or tab switch away from potential. FSM `state.data["contact_id"]` is kept as the per-flow scratch (write on `PotListOpen`, read by flow ENTRY handlers, cleared by `state.clear()` at SAVE boundary). The two-store pattern matches the existing `RedisTraineeSession.current_contact_id` for the obzvon tab — same name, same semantics, different Redis hash.

**Alternative considered + rejected:** add `contact_id: int` to `PotCard` callback_data. **Why rejected:** would require updating 14+ render call sites (`build_main_card_keyboard`, `build_history_keyboard`, every sub-card with `[◀ Назад]`), every test that asserts on serialized callback_data, and forces a 64-byte budget audit per `telegram-features` SKILL §"Rate limits". Redis-backed `current_contact_id` keeps `PotCard.pack()` at its current ~10-byte size and reuses the existing `RedisPotentialSession` infrastructure (already APP-scope, already 30-day TTL).

**Scope:** infrastructure refactor only. NO new features; closes a "Сессия истекла" cliff that affects every compound flow + every picker.

1. **Modify `potential/repositories/redis_potential_session.py`** — VERIFY first via `grep -n "PotentialUIState\|current_contact_id\|class RedisPotentialSession" potential/repositories/redis_potential_session.py` that `current_contact_id` does NOT already exist. Add new typed-dict field + accessor methods:
   - `async def get_current_contact_id(telegram_id: int) -> int | None` — read from `pot:session:{tid}` hash.
   - `async def set_current_contact_id(telegram_id: int, contact_id: int) -> None` — pipelined `HSET` + `EXPIRE` (existing pattern).
   - `async def clear_current_contact_id(telegram_id: int) -> None` — `HDEL`.
   - `PotentialUIState` TypedDict gains `current_contact_id: int | None`.
2. **Modify `potential/features/potential_pipeline/handlers/list.py`** — `handle_pot_list_open`:
   - After `state.set_state(CardSG.viewing) + state.update_data(contact_id=cid)`: ALSO `await session.set_current_contact_id(tid, cid)`.
   - On `PotListOpen` failure path (contact not found): `await session.clear_current_contact_id(tid)`.
3. **Refactor every `PotCard` handler in `potential/features/potential_pipeline/handlers/card.py`** — replace the `contact_id_raw = data.get("contact_id")` pattern with:
   ```python
   contact_id = await session.get_current_contact_id(tid)
   if contact_id is None:
       callback_answer.text = MainCardTemplates.popup_session_expired()
       return
   ```
   Audit: lines 144-145, 312-314, 342-344, plus the `_resolve_contact_id` helper in `handlers/history.py`. After this refactor `state.get_data()` is no longer required for the card-action dispatch path. Flow ENTRY handlers (e.g. `handle_period_entry`) still use `state.update_data(contact_id=cid)` for the duration of the flow — kept as-is so flow internals don't change.
4. **`PotCard.BACK_TO_LIST` clears the session field** — `handlers/card.py` action=BACK_TO_LIST handler: `await session.clear_current_contact_id(tid)` after rendering the list.
5. **Tab switch handler clears the session field** — `call_bot/services/tab_render_coordinator.py::switch_tab` already calls `RedisPotentialSession.save_ui_state` when switching tabs. Add `clear_current_contact_id(tid)` ONLY when switching AWAY from potential (target=obzvon). PM-S10-d: do NOT clear on switch INTO potential (would lose the user's open card).
6. **`PotListPage` (page navigation) keeps the field** — pagination doesn't change which card is open; if the user navigates away from a card via paging, the next click on a NEW contact's `PotListOpen` overwrites the field. No edit needed.
7. **Update DI providers** — `potential/providers/potential_session.py` already provides `RedisPotentialSession` at APP scope; no change. Card handlers in `card.py` already inject `session: RedisPotentialSession` (verify via `grep -n "session: RedisPotentialSession\|session: FromDishka\[RedisPotentialSession\]" potential/features/potential_pipeline/handlers/card.py`). If absent on `handle_pot_history_open` / `handle_pot_history_back`, add it.
8. **Drop FSM dependency from `_resolve_contact_id`** — once card.py reads from session, the helper in `handlers/history.py:_resolve_contact_id` becomes unused. Delete it. Update history handlers to read from session directly.
9. **Tests (MANDATORY)**:
   - **New unit tests** `tests/potential/repositories/test_redis_potential_session.py::TestCurrentContactId` — 4 tests (get returns None when unset, set then get round-trip, clear removes, set survives 7-day TTL via faketime).
   - **New regression test** `tests/potential/scenarios/test_e2e_card_action_after_save.py` — full E2E: seed a treatment_active contact, click 📜 История BEFORE save (works, baseline), then trigger a compound SAVE (verdict_treatment OR archive — pick the one with smallest fixture overhead), then click 📜 История AGAIN. Assert handler dispatched (NOT `popup_session_expired`). Strict regression for the manual UAT bug.
   - **Update existing handler tests** in `tests/potential/features/potential_pipeline/handlers/track_*/` and `tests/potential/features/potential_pipeline/test_card_handlers.py` — every test that mocked FSM `state.update_data(contact_id=…)` must ALSO seed `mock_session.get_current_contact_id.return_value = cid`. Audit via `grep -rn "update_data.*contact_id\|state\.get_data" tests/potential/`. Drift-lock NOT required (tests will fail loudly if a handler still reads from FSM).
   - **Source-grep test** `tests/libs/middleware/test_card_action_no_fsm_read.py` (or similar location) — `re.compile(r'state\.get_data\(\).*contact_id')` over `potential/features/potential_pipeline/handlers/card.py` and `handlers/history.py` returns 0 matches. Catches "added a new PotCard action that read FSM" regression.
10. **Manual UAT after fix (mandatory before merge to main)** — re-run the original repro: open контакт «Б Анализы сданы (вердикт)», click verdict_treatment flow with text+date, after SAVE click 📜 История → MUST show history sub-card, NOT `Сессия истекла`. Then click ◀ Назад → main card re-renders. Then click 🌙 Месячные → must dispatch (state line: "Цикл не назначен"). Then ◀ К списку → must clear session (verify: open same contact again, click 📜 История before any flow → should still work).
11. **Update specs and rules (MANDATORY — part of phase completion per rule 1.1)**
    - `docs/potential/architecture.md` — add §20 "Card-context persistence (Phase S10)" — recipe + diagram + rationale (FSM = per-flow scratch, Redis session = per-card-view).
    - `.claude/rules/handlers.md` §32 — add: PotCard handlers MUST read `contact_id` from `RedisPotentialSession.get_current_contact_id`, NOT from FSM. Future PotCard actions added to `CardAction` enum require ZERO FSM reads.
    - `.claude/rules/dependency-injection.md` — note that `PotentialSessionProvider` is consumed by both list/card handlers and the card-action dispatch path.
    - `CLAUDE.md` — append S10 DONE bullet next to S9.
    - This file (development-plan.md) — remove S10 from pending; bump done range to "S1a–S10 DONE".

**Post-work:** standard cycle (`/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` (or manual 6-pass) → `/commit` → `/progress`).

**Persistent rules that survive S9 (still apply to any future phase):**

**State persistence rule (MANDATORY):** every piece of per-user / per-session state (FSM data, flow-in-progress data, session fields, caches with semantic meaning, locks, counters) lives in Redis. Zero in-memory module-level dicts or sets holding user data. Bot restart must NOT lose any in-progress trainee flow. aiogram FSM uses `RedisStorage`; custom state uses `Redis` Hash/String keys with explicit key schemas. Only truly transient process-local state is allowed in memory: `asyncio.Task` strong-reference sets (`_pending: set[Task]` with `add_done_callback(set.discard)`) and TTLCaches where the cache miss is acceptable post-restart (e.g. denied-user lookup cache).

**Bilingual UI rule (MANDATORY):** every UI-text the trainee sees — topic titles, message bodies, button labels, placeholders, popups, hints, auto-criteria suggestions — MUST go through `libs.i18n._t(ru, uz)`. The language is picked from `_lang_var` ContextVar (set by `LangMiddleware` from `event.from_user.language_code`, default `ru`). Hardcoded Russian strings in `potential/` are forbidden except: persisted values (event_type, reason_code, FilterCategory — stability rule PM-1), log event names (snake_case), exception messages, code comments/docstrings. Existing enum values (City, BloodType) use the `_city_display()`/`_blood_type_display()` helpers in `libs/i18n.py`. Every templates file MUST have at least one test that asserts the UZ branch via `_lang_var.set("uz")`. See `docs/potential/architecture.md §0` for full details.
