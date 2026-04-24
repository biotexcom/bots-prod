тепекакикак# Development Plan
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
#### Phase S5c: Replace reply-keyboard tabs with inline-tabs on anchor message + /start batch-delete — DONE (2026-04-24)
**Context:** Phase S5b shipped `ReplyKeyboardMarkup` with two labels (`📞 Обзвон` / `💎 Потенциальные`) that the trainee taps to switch tabs. Dev-server test revealed it can't work in production: a tap sends a regular text message that is intercepted by `ContentFilterMiddleware` on the first sub-router (trainee `batch_router` / potential `list_router`) BEFORE aiogram reaches `tab_switch_to_*` handlers. Reordering doesn't help — the middleware applies globally to messages. Also: every tap creates a new trainee DM message ("phantom echo"), which is noise. Solution — drop reply-keyboard entirely; put **inline tab buttons on a persistent anchor message**.
**Target UX:**
- One persistent anchor message above the main message. On it — a single row of two inline buttons: `📞 Обзвон` and `💎 Потенциальные`.
- Active tab — green (`style="success"`, Bot API 9.4+). Inactive — blue (`style="primary"`). No checkmarks in text.
- Tap inactive → edit anchor row (swap colors) + edit main message to new tab content. Zero new messages in chat.
- Tap already-active → toast popup `"Эта вкладка уже активна"` / `"Bu tab allaqachon faol"` via `callback.answer(show_alert=False)`. No edits.
- `/start` does NOT accumulate chat history anymore. It batch-deletes every bot message sent since the last `/start` (anchor + main + any sub-card edits + onboarding leftovers) via `bot.delete_messages(chat_id, [...])` (Bot API 6.7+, max 100 per call), then re-installs fresh anchor + main.
**Scope — delete:**
- `libs/templates/main_keyboard.py::main_reply_keyboard` / `opposite_tab_label` and all `ReplyKeyboardMarkup` imports.
- `call_bot/features/trainee/handlers/tab_switch_to_obzvon.py` (text handler).
- `potential/features/potential_pipeline/handlers/tab_switch_to_potential.py` (text handler).
- `RedisTraineeSession.{save,get}_keyboard_anchor_msg_id` (replaced by `anchor_msg_id`).
**Scope — add / change:**
- `libs/templates/main_keyboard.py` — keep constants `OBZVON_LABELS` / `POTENTIAL_LABELS` / `ALL_TAB_LABELS` / `ActiveTab`. Add `build_tab_row(active_tab) -> list[InlineKeyboardButton]` (two colored buttons, `callback_data=TabSwitch(to=...).pack()`) and `tab_already_active_popup() -> str` (bilingual).
- `call_bot/features/trainee/callbacks.py` — add `TabSwitch(CallbackData, prefix="tab")` with `to: Literal["obzvon","potential"]`.
- `call_bot/services/main_message_service.py` — replace anchor `"☰"` with inline-tab anchor. Add `update_anchor_tab(tid, active_tab)` (uses `editMessageReplyMarkup`). `install_initial_keyboard` → `install_main` (sends anchor + main, saves both ids).
- `RedisTraineeSession` — rename `keyboard_anchor_msg_id` → `anchor_msg_id`. Add `cleanup_msg_ids: list[int]` ({track, get, clear}) for /start batch-delete. Add one-shot `drain_legacy_keyboard_anchor` to migrate existing users.
- One new handler `tab_switch_callback.py` in trainee router (handles both `to=obzvon` and `to=potential` via `TabSwitch.filter()`). Coordinator service `TabRenderCoordinator` keeps DI ≤5: fetches list/card via existing `CardDataFetcher` / `ListPageFetcher`, calls `MainMessageService.render_main` + `update_anchor_tab`. Potential router no longer needs its own tab-switch handler.
- `/start` in `call_bot/features/trainee/handlers/start.py` — before sending fresh anchor/main, read `cleanup_msg_ids` from Redis, `bot.delete_messages` in chunks of 100 (suppress `TelegramBadRequest`/`TelegramNotFound`/`TelegramForbiddenError`), clear the list. Track every subsequent bot-sent message id into `cleanup_msg_ids` (MainMessageService + sub-card renders).
**Tests:**
- `libs/templates/main_keyboard.py` property tests (colors, labels, callback_data round-trip, popup bilingual via `_lang_var`).
- `MainMessageService.update_anchor_tab` — asserts `editMessageReplyMarkup` called, text untouched.
- `TabRenderCoordinator` — active-tap returns popup text (no edits); inactive-tap edits both anchor + main; `ContactNotFoundError` from card fetch renders list fallback.
- `RedisTraineeSession` — `cleanup_msg_ids` track/get/clear round-trip (fakeredis); `drain_legacy_keyboard_anchor` returns + deletes key once.
- `/start` handler — batch-delete path when `cleanup_msg_ids` present; silent pass when empty; `TelegramBadRequest("message can't be deleted")` suppressed.
- Scenario test: two `/start` in a row → first leaves 2 msgs, second deletes them first and installs fresh pair.
**Validation:**
- `git grep "main_reply_keyboard\|opposite_tab_label\|keyboard_anchor_msg_id\|tab_switch_to_obzvon\|tab_switch_to_potential"` → zero hits.
- Live dev test: tap inactive tab → only edits, no new messages; tap active → toast appears; `/start` after 5 taps → chat shrinks to exactly 2 messages (anchor + main).
**Update specs and rules (MANDATORY):**
- `.claude/rules/handlers.md` §28–31 — rewrite around inline tabs; drop `tab_switch_to_*` sections; document `cleanup_msg_ids` + batch-delete in /start.
- `.claude/rules/middleware.md` §18 — drop the "tab-switch sub-routers must register BEFORE content-filter" note (no longer relevant — callback-based).
- `.claude/rules/templates.md` §11 — replace reply-keyboard note with inline-tab note (colored buttons + popup via `_t`).
- `.claude/rules/project-structure.md` — remove `tab_switch_to_{obzvon,potential}.py`, add `tab_switch_callback.py` + `TabRenderCoordinator`.
- `CLAUDE.md` "Potential pipeline package" — replace "persistent `ReplyKeyboardMarkup`" wording with "persistent inline-tab anchor message".
- `docs/potential/architecture.md` §0 — update UX description.
- `development-plan.md` §4 — mark S5c DONE (this section).
**Post-work (MANDATORY):** `/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` (6 subagents) → `/commit` → `/progress`.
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
New pipeline package `potential/` alongside `call_bot/`. Full architecture: `docs/potential/architecture.md`. Business specs: `docs/potential/*.md`.

**All phases commit to `master` only.** No deploy tags, no `main` merges during development. Production deploy is decided separately, outside this plan.

**State persistence rule (MANDATORY — all potential phases):** every piece of per-user / per-session state (FSM data, flow-in-progress data, session fields, caches with semantic meaning, locks, counters) lives in Redis. Zero in-memory module-level dicts or sets holding user data. Bot restart must NOT lose any in-progress trainee flow. aiogram FSM uses `RedisStorage`; custom state uses `Redis` Hash/String keys with explicit key schemas. Only truly transient process-local state is allowed in memory: `asyncio.Task` strong-reference sets (`_pending: set[Task]` with `add_done_callback(set.discard)`) and TTLCaches where the cache miss is acceptable post-restart (e.g. denied-user lookup cache).

**Bilingual UI rule (MANDATORY — all potential phases S1b-S7):** every UI-text the trainee sees — topic titles, message bodies, button labels, placeholders, popups, hints, auto-criteria suggestions — MUST go through `libs.i18n._t(ru, uz)`. The language is picked from `_lang_var` ContextVar (set by `LangMiddleware` from `event.from_user.language_code`, default `ru`). Hardcoded Russian strings in `potential/` are forbidden except: persisted values (event_type, reason_code, FilterCategory — stability rule PM-1), log event names (snake_case), exception messages, code comments/docstrings. Existing enum values (City, BloodType) use the `_city_display()`/`_blood_type_display()` helpers in `libs/i18n.py`. Every templates file MUST have at least one test that asserts the UZ branch via `_lang_var.set("uz")`. See `docs/potential/architecture.md §0` for full details.


#### Phase S6: Track C + finals (programme / not joined / archive / queue) + S5c-discovered fixes
**Context:** All finalization paths. `[💭 Другое]` track with exclusivity rule (blocks А/Б). `[🏁 Финал]` with preconditions. Archive with auto-criteria suggestions. Return to queue with history suggestion. `PreconfirmTextInputFlow` used for archive + callback-flow. **Plus 3 S5c-discovered fixes folded into this phase before the Track C work begins** (they are blockers for QA on the same trainee surface).
**Bilingual UI (MANDATORY):** all mode banners (Режим 2/4/5), exclusivity popups, finale preconditions popup, archive auto-criteria `Suggestion.label` texts, callback-flow history suggestions, confirmation cards — all via `_t(ru, uz)`. The two `PreconfirmTextInputFlow` instances MUST localize both `suggestion_builder` labels AND inner `text_input` prompts.

**S5c-discovered fixes (MUST land FIRST in S6 — block QA of new flows):**

0a. **Calendar — remove built-in English `Cancel` + `Today` buttons.** `aiogram_calendar.SimpleCalendar._get_month` always appends a `cancel_row` with `cancel_caption` + `today_caption` (hardcoded; no `disable=True` flag). Two duplicates appear today: library-`Cancel` (English, useless because we have our own bilingual `◀ Отмена` row from `DatePickerFlow`) and library-`Today` (English, no localization). Fix: subclass `SimpleCalendar` in `libs/flows/date_picker.py` (e.g. `_NoExtrasCalendar`), override `_get_month` to drop the last row before returning the markup, and use it inside `build_calendar(lang)` instead of `SimpleCalendar(...)`. **Spec update:** `.claude/rules/dev-setup.md` — note the `_NoExtrasCalendar` decision + invariant "calendar markup last row is ALWAYS day-grid, never library buttons".

0b. **EVERY sub-card button reads FSM `contact_id` after `state.clear()` was called by a flow SAVE handler — broken by design.** Sites:
   - `potential/features/potential_pipeline/handlers/track_b/sub_card_buttons.py::_re_render_main` (`◀ Назад` → `track_b_back_no_contact_id` warning, silent no-op).
   - `libs/flows/text_input_llm.py::_on_entry` line 199 (`KeyError: 'contact_id'` when trainee clicks `❌ Не пришла` after a calendar SAVE — entry into `analyses_cancel_flow`).
   - `libs/flows/date_picker.py::_on_entry` line 127 (`KeyError: 'contact_id'` when trainee clicks `📅 Перенести` after SAVE — entry into `analyses_reschedule_picker`).
   - `analyses_submit.py` (`✅ Пришла` button) — same pattern.
   - All Track A analogous buttons (period reschedule, period cancel, coke stop, sub-card BACK).
   Triggered by: any sub-card button reached via a fresh SAVE flow that called `state.clear()` (per `handlers.md §38` consumer contract). FSM data is wiped → `data["contact_id"]` is missing → `KeyError` (in flow entries) or silent fallthrough (in BACK handlers).
   **Fix:** stop relying on FSM for `contact_id`. Encode it directly in EVERY sub-card button's `CallbackData`:
   - `TrackBSub`, `TrackASub`, `TrackCSub` (S6) gain a `contact_id: int` field — already within 64-byte payload budget (`trkb:WAITING_BACK:123` ~ 23 bytes).
   - All flow entry handlers read `contact_id` from the unpacked callback_data, then `state.update_data(contact_id=...)` BEFORE handing off to the flow's `_on_entry`. (libs/flows still reads FSM — that's the contract for the inner steps; only the entry must populate it.)
   - Drop the FSM-read in BACK handlers; read from `cb.callback_data` instead.
   **Mandatory regression scenarios** (Track B): `BACK after SAVE`, `Не пришла after SAVE`, `Перенести after SAVE`, `Пришла after SAVE` — all four buttons must work without FSM contact_id. Same set for Track A + Track C in S6.

0c. **Main card has no `◀ К списку` button — trainee cannot return to the candidate list from the card view.** Site: `potential/features/potential_pipeline/render/main_card.py::build_main_card_keyboard`. Currently the card shows the 6 action buttons (Месячные / Анализы / Другое / Финал / История / В обзвон / В архив) but no row for "back to list". Fix: add `◀ К списку` button (bilingual via `_t`) that fires `PotCard.BACK_TO_LIST` callback (already exists at line for the list-render path — add it at the bottom of the card keyboard too). Reuses `RedisPotentialSession.get_ui_state` to restore the saved `page` + `filter` so trainee returns to the exact same list state. **Spec update:** `docs/potential/main-card.md` — add the BACK button to the keyboard layout diagram. **Test:** scenario `card → click ◀ К списку → list rendered with previous page/filter`.

1. **`compute_track_c` — full** — empty, active, overdue, closed_success, closed_negative.
2. **Handler `[💭 Другое]` with exclusivity** — `popup_if` when track A/B active ("⚠️ Сначала отмени активные действия"). Otherwise `TextInputWithLLMFlow` (description) + `DatePickerFlow` (end_date) → `action_scheduled(kind=other)` with bilingual.
3. **Handlers `[✅ Готово]` / `[📅 Перенести]` / `[❌ Отменить]`** — standard pattern (completed / extended / cancelled).
4. **Handler `[⏳ Месячные]` / `[🧪 Анализы]` when C active** — popup "⚠️ Сначала закрой Другое".
5. **Handler `[🏁 Финал]`** — check preconditions (`coke_course_finished` + `analysis_result(ok)` events exist). If not met → popup "⚠️ Доступно после коки + анализы ok". Otherwise render sub-card with 2 buttons.
6. **`[✅ Попала в программу]`** — single-step save. Transaction: `contact_joined_program` event + `UPDATE contacts.status='in_program', in_program_at=now()`. Render Режим 4. Fire-and-forget `hide_if_empty` if last candidate.
7. **`[🏁❌ Не попала]`** — `TextInputWithLLMFlow` → `contact_not_joined_program` with bilingual. Render Режим 5.
8. **`[🗑 В архив]`** — `PreconfirmTextInputFlow` with auto-criteria (age out of range / cesarean ≥2 / no children / doctor rejection). Save → transaction `contact_archived` event + `UPDATE contacts.archived_at` + RPC `move_to_trash`. Confirmation card with `[◀ К списку]`.
9. **`[↩️ В обзвон]`** — `PreconfirmTextInputFlow` with history last-cancellation suggestions. Save → transaction `contact_returned_to_queue` event + `UPDATE contacts.status=HOT/WARM, assigned_to=NULL, available_from=now()+30d`. Confirmation card.
10. **Finalization cards rendering** — Режим 2 (C active, hides A/B), Режим 4 (in_program), Режим 5 (not_joined), Режим 3 already in S5.
11. **Tests** — scenarios "другое → готово", "другое → попытка месячные → popup", "финал недоступен → popup", "→ попала в программу", "→ не попала + возврат в обзвон", "архив с авто-критерием", "возврат в обзвон с history suggestion".
12. **Update specs and rules (MANDATORY)**
   - **docs/potential/other-flow.md**: verify all flows + exclusivity.
   - **docs/potential/final-flow.md**: verify conditions + two buttons + Mode 4/5.
   - **docs/potential/archive-flow.md**: verify auto-criteria + doctor-reject reuse + manual fallback via Preconfirm.
   - **docs/potential/callback-flow.md**: verify history suggestion + 30-day available_from.
   - **docs/potential/main-card.md**: verify Modes 2/4/5.
   - **docs/potential/db-schema.md**: verify `action_scheduled(other)`, `contact_joined_program`, `contact_not_joined_program`, `contact_archived`, `contact_returned_to_queue` payloads.
   - **docs/potential/architecture.md**: mark S6 DONE in §17.
   - **.claude/rules/project-structure.md**: add Track C + archive + callback + final handlers.

#### Phase S7: History + filters + polish
**Context:** Final UX polish. `[📜 История]` sub-card with chronological event log + session separators (different trainees). 10 filter categories with live counts + menu UI. Pagination refinement. Any remaining edge cases.
**Bilingual UI (MANDATORY):** session-separator text, event-type emoji+label mapping, 10 filter category names, "Сбросить"/"Назад", filter counts header (`Потенциальные (5/47 • Фильтр: ⏳ Ждут месячные)`), plural forms via `_plural_ru` / `_plural_uz` — all via `_t(ru, uz)`. Final completion check (see architecture §0) MUST pass: zero hardcoded Russian UI strings outside templates/constants.
1. **History sub-card** (`render/history_view.py`) — read all events for contact, render chronologically with emoji per event type. Use `reason_ru` or `reason_uz` based on `_lang_var.get()`. Add session separators: `━━━ Работа trainee {name} ({period}) ━━━` based on `added_to_pipeline` → `contact_returned_to_queue` chain. Current session marked `← ты`.
2. **Empty-history handling** — disabled `[📜 История]` button with popup when no events besides `added_to_pipeline`.
3. **`get_filter_counts` real implementation** — single SQL with `COUNT(*) FILTER (WHERE ...)` for 10 categories. No caching — fresh on every click per `potential-list-ui.md`.
4. **Filter category predicates** — 10 functions mapping `FilterCategory` to SQL `WHERE` fragment (joined with events or on contacts). Example: `OVERDUE` = any active track with past date.
5. **Filter menu UI** — `render/filter_view.py`, 10 buttons + `[🗑 Сбросить]` + `[◀ Назад]`. Active category `style="success"`, count=0 categories `style="danger"` (disabled).
6. **Header update** — `📋 Потенциальные (5/47 • Фильтр: ⏳ Ждут месячные)` when filter active.
7. **`return_to` state** — when opening card: store current `page` + `filter` in FSM data; `[◀ К списку]` restores exact page+filter.
8. **`PotFilter` callback handlers** — select category, reset, back.
9. **Polish edge cases** — name truncation in list (first + last only), phone icons (⭐📱💬), BMI zones, hint plural forms ("1 день / 2 дня / 5 дней"), translation cache-miss behavior (fallback show original text with warning emoji).
10. **Tests** — scenario "history chronology with 2 trainee sessions", "filter → counts correct", "filter → empty result", "polish: long name truncation", "BMI zones", "plural forms via `_plural_ru`".
11. **Update specs and rules (MANDATORY)**
   - **docs/potential/history.md**: verify chronology rendering + session separators + visibility rules.
   - **docs/potential/potential-list-ui.md**: verify filter menu + counts + header + all 10 categories.
   - **docs/potential/main-card.md**: verify top block polish (BMI, phone icons, truncation).
   - **docs/potential/architecture.md**: mark S7 DONE in §17. Celebrate completion.
   - **.claude/rules/project-structure.md**: add history + filter handlers/templates.
   - **.claude/rules/testing.md**: add potential scenario tests + property tests for `compute_*`.
   - **CLAUDE.md**: update potential section to note all 7 phases shipped.

#### Phase S8: E2E QA automation via mock_server (LAST phase)
**Context:** After S7 ships all features, lock them in with end-to-end automated tests that drive the full trainee surface through `MockTelegramBot` (`tests/mock_server/`). Goal — replace ~80% of manual click-testing with `pytest`-runnable scenarios so future regressions surface instantly. Addresses the gap discovered during S5c testing: project has `mock_server` infrastructure (FakeTelegramServer + ChatState + tracker + client) but only 6 handler-tests use it; potential `scenarios/` package goes through services directly, not via Telegram updates.
**Bilingual UI rule still applies** — every assertion checking trainee-facing text must check both `_lang_var.set("ru")` and `_lang_var.set("uz")` branches (where the text differs).

1. **`tests/potential/scenarios/test_e2e_*.py` — write 12-15 mock-server-driven scenarios** that drive the full trainee flow via `MockTelegramBot.send_message("/start")` + `click_button(...)` + assertions on `get_last_bot_message()` / `get_conversation()`:
   - **e2e_obzvon_call_cycle**: /start → batch list → click contact → 📞 Call → CALL_END webhook → disposition → next contact.
   - **e2e_tab_switch_obzvon_to_potential**: /start → tap 💎 → list rendered with proper page/filter, anchor flipped colours.
   - **e2e_tab_switch_already_active_popup**: tap active tab → toast appears with bilingual text, no edits.
   - **e2e_start_batch_delete**: trigger 5 sub-card sends → /start → only anchor + main remain (cleanup_msg_ids drained).
   - **e2e_start_legacy_drain**: pre-seed Redis with `keyboard_anchor_msg_id` → /start → ReplyKeyboardRemove sent + legacy id deleted + tracked.
   - **e2e_track_a_full_cycle**: open card → 🍒 Месячные → calendar → set date → sub-card → start coke → finish.
   - **e2e_track_b_full_cycle**: 🧪 Анализы → calendar → set appointment → sub-card → 📅 Перенести → calendar → ❌ Не пришла → text input → result.
   - **e2e_track_c_other**: 💭 Другое → text + date → exclusivity popup when ⏳ Месячные tapped.
   - **e2e_finale_in_program** + **e2e_finale_not_joined** + **e2e_archive_with_auto_criteria** + **e2e_callback_to_queue**.
   - **e2e_history_with_session_separators**: pre-seed events from 2 trainees → 📜 История → assert chronological output + separator.
   - **e2e_filter_menu**: pick filter → counts update → header reflects active filter → reset.
   - **e2e_card_back_to_list_restores_filter_and_page**: open card from filtered page 2 → ◀ К списку → list rendered at page 2 with same filter.

2. **Regression scenarios for S5c-discovered bugs** (each gets a dedicated `test_regression_*.py`):
   - `test_regression_track_b_back_after_save` — covers the PM-S6-0b bug (KeyError contact_id in BACK / cancel-flow / reschedule-picker after fresh SAVE).
   - `test_regression_pagination_keeps_html_bold` — `editMessageText` request must have `parse_mode == "HTML"` for ALL pagination clicks.
   - `test_regression_appointment_date_iso_round_trip` — write event with datetime ISO → read via compute_track_b → assert no ValueError + correct date.
   - `test_regression_calendar_no_english_buttons` — open calendar → assert keyboard contains NO `Cancel` / `Today` text.

3. **`MockTelegramBot` upgrades** — add helpers if missing:
   - `assert_message_html_bold("text")` — validates last sent/edited message has `<b>` rendered as Telegram bold (parse_mode=HTML check on the request).
   - `assert_inline_button_styles({"📞 Обзвон": "success", "💎 Потенциальные": "primary"})` — colored-button validator.
   - `simulate_legacy_s5b_session(tid)` — Redis pre-seed helper.
   - `assert_no_unhandled_errors()` — final assertion that no `unhandled_error` log fired during the scenario.

4. **CI integration** — `pytest tests/potential/scenarios/test_e2e_*.py` and `tests/potential/scenarios/test_regression_*.py` should run as separate `xdist_group` (`mock_server`) so they don't fight the DB-grouped tests. Total runtime budget: ≤ 30 sec for the whole E2E sweep.

5. **Coverage target** — every handler in `call_bot/features/trainee/handlers/` and `potential/features/potential_pipeline/handlers/` must be reached by at least one E2E scenario. Add coverage report as part of `/test-quality`.

6. **Update specs and rules (MANDATORY)**
   - **`.claude/rules/testing.md`**: add §"E2E scenarios" with the `MockTelegramBot` recipe, required helpers, xdist grouping rules.
   - **`docs/potential/architecture.md`**: mark S8 DONE in §17. Note that potential pipeline now has E2E coverage matching production happy-paths.
   - **`CLAUDE.md`**: bump test-suite count + note that all manual click-testing is now optional (sanity-check before deploy only).

**Post-work:** standard cycle (/lint → /test-quality → /audit → /pr-review-toolkit → /commit → /progress).

### visa_bot — deleted in Phase S4c (2026-04-22)
Codebase no longer contains `visa_bot/`. Specs preserved in `docs/visa/` for the future rewrite (status banner in `docs/visa/architecture.md`).
