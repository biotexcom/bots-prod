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

#### Phase S5b: Replace forum-topics with single-chat reply-keyboard tabs — DONE (2026-04-23)
See `docs/plans/2026-04-23-phase-s5b-replace-topics-with-tabs.md` and PROGRESS.md for the full implementation summary. Historical context preserved below.

**Context (why this phase existed):** during S5 testing the topic-based UX produced a cluster of bugs that all share one root cause — Telegram private-chat forum-topics. Issues observed live:
1. `/start` sent inside the `⭐ Потенциальные` thread is consumed by `call_trainee` router (priority -1) because trainee router has no topic filter. Onboarding lands in `📞 Обзвон` instead of rendering the candidate list.
2. Topic icon is rendered as the first-letter fallback (`П` on yellow) — `bot.create_forum_topic` ignores emoji inside `name`; we never pass `icon_custom_emoji_id`.
3. The "Все" feed shows a flood of native topic separators because trainee onboarding sends 4 messages and topic creation injects two service messages.
4. Every uvicorn restart in dev triggers `redis.flushdb()` (`libs/dev/redis_hooks.py`) which preserves only `menu:*` keys; `trainee:session:*` and `pot:session:*` are lost, so `ensure_*_topic` recreates topics → duplicate `Обзвон`/`Потенциальные` tabs in the chat header.
5. After the first onboarding "Далее →" click, `callback.message.answer(...)` (`onboarding.py:114, 122`) does NOT inherit `message_thread_id` — steps 2/3 + the batch-list message land in the root DM, visible only in the "Все" feed. Same pattern in `render_batch_list` (edits the root-DM message).

**Decision:** drop forum-topics entirely. One private DM with a persistent ReplyKeyboardMarkup that has exactly ONE button — the inactive tab. Tap → `active_tab` flips in Redis → main message redrawn → reply-keyboard redrawn with the opposite single button. Default tab on `/start` = `obzvon`. The visible button is therefore always "switch to the other tab" (`💎 Потенциальные` while in Обзвон, `📞 Обзвон` while in Потенциальные).

**Onboarding is REMOVED** — no more 3-step "📋 Список контактов / 📞 Как звонить / 💡 После звонка" messages, no "Понял →" button, no `OnboardingTemplates` class, no `trainee_session.save_onboarding_step` state machine. `/start` produces EXACTLY one main message with the batch list (or an empty-state placeholder if no free contacts) + the persistent reply keyboard. The trainee is expected to have been briefed outside of the bot; repeated `/start` just refreshes the main message.
- Why ReplyKeyboard not InlineKeyboard tabs: reply buttons are anchored above the input bar, never scroll away when webhook/CALL_END renders new content.
- Why "single button that swaps", not two with active-marker: zero visual ambiguity — the button you see IS the action you can take. Active tab is communicated by the main message content itself.

**Goal:** every trainee-facing surface (onboarding, batch-list, contact card, candidate list, sub-cards, pickers, text-input flows) writes to ONE main message in the root DM, identified by `main_msg_id` in Redis. Tab switching is a `Message`-text handler (`F.text == "📞 Обзвон"` / `F.text == "💎 Потенциальные"`) that re-renders the main message under the new tab.

**Persistence layout (Redis):**
- `trainee:session:{tid}` Hash gains `active_tab: "obzvon" | "potential"`, `main_msg_id: int` (replaces both `msg_id`s used today), and `current_contact_id: int | None` (which contact the trainee currently has open in the Обзвон card; `None` = batch list).
- `trainee:session:{tid}.thread_id` and `pot:session:{tid}.thread_id` REMOVED.
- `pot:session:{tid}` keeps UI state fields (`page`, `filter`, `opened_contact_id`); `msg_id` field deleted (folded into `trainee:session.main_msg_id`). `opened_contact_id` is still used for the in-tab `[◀ К списку]` button INSIDE Потенциальные, but is NOT consulted on tab-switch (see "Tab switch behaviour" below).
- Consider folding `RedisPotentialSession` into `RedisTraineeSession` as a unified `RedisMainSession` — less duplication, single TTL refresh, one source of truth for the main message id.

**Webhook behaviour (CALL_END / CALL_ANSWER) — "free switching, render-from-state":**
- Webhook ALWAYS writes into `RedisCallState` (per-contact state: `is_calling`, `answered`, `result`, `cause`, etc.) — exactly as today.
- If `active_tab == "obzvon"` AND the trainee currently has THIS contact open (`current_contact_id == webhook.contact_id`) → re-render the contact card into `main_msg_id` (`fire_and_forget_card_render`). Same UX as today.
- Otherwise (active_tab == "potential" OR a different contact is open) → SKIP the render. State is already saved in Redis; the next time the trainee opens this contact card OR taps `📞 Обзвон` while this contact is the current one, `TraineeCardService.fetch_card` reads the live `RedisCallState` and `render_card` paints the up-to-date state.
- NO notification messages, NO inline-button-with-callback shortcuts, NO lock-flag, NO temporary "please wait" popup. The trainee freely switches tabs whenever; whatever the webhook recorded is what they see when they come back.

**Tab switch behaviour (when trainee taps the visible reply-keyboard button):**
- `📞 Обзвон` (visible while active_tab == "potential") → flip `active_tab="obzvon"`. Render decision:
  - `current_contact_id is not None` → render the contact card via `TraineeCardService.fetch_card` + `render_card` (state is whatever `RedisCallState` currently holds, including any kept-while-away webhook updates — e.g. "💔 звонок оборвался" with the `🔄 Обновить` button still attached).
  - `current_contact_id is None` → render the batch list via `render_batch_list`.
- `💎 Потенциальные` (visible while active_tab == "obzvon") → flip `active_tab="potential"`. **ALWAYS render the candidate list** (`ListPageService.fetch_page` with stored `page` + `filter`). Do NOT restore an opened candidate card. Rationale: the trainee comes here to scan/work the queue — fresh list lets them see new states, react to new candidates, and pick what to act on. Reopening a stale card every time would force an extra "back to list" tap.
- Both handlers also re-send the persistent reply-keyboard with the OPPOSITE single-button (`main_reply_keyboard(active_tab)`).
- Tap-spam protection: existing `ThrottleMiddleware` already debounces callback queries. For `Message`-text taps add a tiny per-user throttle if needed (otherwise rapid double-tap renders twice — harmless but wasteful).

**Reply-keyboard lifecycle (business rules, not code):**
- Always ONE button visible above the input bar, showing the OPPOSITE tab name.
- Appears on the very first `/start` together with the first main message. Persists for the whole session.
- NEVER disappears on its own: not during a call, not while waiting for CALL_END, not when webhook arrives, not when the trainee opens a sub-card, not during text-input/date-picker flows, not while Mini App is open in webview.
- Button text is locked to the inactive tab: `[💎 Потенциальные]` while in Обзвон, `[📞 Обзвон]` while in Потенциальные. No "active marker" variant — the visible button IS the action.
- Changes in exactly TWO moments:
  1. On tab switch — after flipping `active_tab`, the keyboard is re-sent with the opposite single button.
  2. On the very first /start — keyboard is installed.
- `ReplyKeyboardRemove` is NEVER used, not even during Mini App. The Mini App opens in a separate webview and does not conflict with the reply-keyboard.
- Tapping a button never shows a popup, never confirms, never waits. It is the action itself. (Popups exist only for InlineKeyboard via `callback.answer(show_alert=True)` — we don't use inline tabs.)
- If the trainee types an arbitrary text that is NOT one of the two tab labels → normal ContentFilterMiddleware rules apply (soft "use the buttons" message; in text-input FSM states the typed text is the flow input).
- i18n: if the UI language is `uz`, button labels are the Uzbek variants via `_t(ru, uz)`. Text-filter handlers must accept BOTH language variants (`F.text.in_({"💎 Потенциальные", "💎 Potensial"})`).

**Edge cases (must be covered by tests / live verification):**
- Trainee clicks `📞 Позвонить` → switches to `💎 Потенциальные` → call ends in the background → switches back. Card shows the final result + disposition buttons (state was saved by webhook, render-from-state on switch).
- Webhook lost (Unitalk did not deliver CALL_END) → state stays `is_calling=true`. Switching to Потенциальные and back → card still shows "📞 Звонок идёт". Trainee taps `🔄 Обновить` → existing Unitalk-history fallback fetches the result and updates the card.
- Trainee opens contact A → tabs to Потенциальные → opens candidate B → tabs back to Обзвон → contact A is shown again (NOT B), because `current_contact_id` was set to A on the original open.
- uvicorn restart in dev: with `trainee:session:*` added to `redis_hooks.preserved_keys`, `active_tab`, `main_msg_id`, `current_contact_id` survive. No tab/topic duplication, no lost session.
- Redis fully wiped (manual `flushdb`): on the next text from the trainee, if `active_tab is None` → default to `obzvon` and render batch.
- Mini App open while `active_tab` switches: Mini App is a separate webview, unaffected. After webview close, `PUT /api/webapp/form/{id}` triggers a card re-render — same `active_tab`-aware logic as the webhook.

**1. Delete (production code):**
- `libs/telegram/topics.py`
- `libs/telegram/protocols.py` — `CallTopicEnsurer`, `PotentialTopicEnsurer`, `PotentialTopicHider`, `PotentialTopicRefresher`, `TopicApi`
- `libs/telegram/filters.py::TopicFilter` (keep `PrivateChatFilter`)
- `call_bot/services/call_topic_service.py` + `call_bot/providers/call_topic_service.py`
- `potential/services/topic_service.py` + `potential/providers/topic_service.py`
- `potential/errors.py::TopicCreationError`
- `potential/common/constants.py` — `TOPIC_TITLE_RU/UZ`, `TOPIC_ICON_EMOJI`, `topic_title()`
- `call_bot/features/trainee/handlers/onboarding.py` — entire file (router + `send_onboarding` + `_kb_next` + `_kb_understood` + `on_next_step` + `on_understood` callback branching)
- `call_bot/features/trainee/templates/onboarding.py` — `OnboardingTemplates` class (`step_contacts`, `step_calling`, `step_disposition`, `btn_next`, `btn_understood`)
- Onboarding state accessors in `call_bot/repositories/redis_session.py`: `save_onboarding_step`, `get_onboarding_step`, any `track_msg_id` flows used only for onboarding.

**2. Delete (tests):**
- `tests/libs/telegram/test_topics.py`
- `tests/call_bot/services/test_call_topic_service.py`
- `tests/potential/services/test_topic_service.py`
- `tests/potential/scenarios/test_s1b_disposition_creates_topic.py`
- `TopicFilter` cases in `tests/libs/telegram/test_filters.py`
- All onboarding tests (step progression, Понял-button, `send_onboarding(thread_id=...)` assertions) across `tests/call_bot/features/trainee/` and any scenario test that walks through onboarding screens.

**3. Rewrite (production):**
- `call_bot/features/trainee/__init__.py::setup` — drop topic filters; `setup` becomes sync again, no `container` arg
- `call_bot/features/trainee/handlers/start.py::cmd_start` — reduced to: `reconcile` → `reset_keep_cursor` → `load_batch` → `render_batch_list` (or empty-state placeholder with `🔄 Обновить`) → set `active_tab="obzvon"`, save `main_msg_id`, send reply keyboard `[💎 Потенциальные]`. No `ensure_*_topic`, no `thread_id`, no `send_onboarding` call. Repeated `/start` does the same — idempotent refresh of the main message.
- `call_bot/features/trainee/handlers/batch.py` + `render_batch.py` — drop `thread_id`; `render_batch_list` edits `main_msg_id`
- `call_bot/features/trainee/handlers/card.py` + `render_card.py` — same
- `call_bot/api/routes/call_end.py` + `call_answer.py` — implement webhook behaviour above (read `active_tab`; either edit main, or send notification message)
- `call_bot/api/routes/webapp/contact.py` — drop `_pending_topic_tasks` + `ensure_potential_topic`
- `call_bot/services/disposition_service.py` — drop `_potential_topic.ensure_potential_topic(...)`
- `call_bot/providers/disposition.py` — drop `PotentialTopicEnsurer` dep
- `call_bot/repositories/redis_session.py` — remove `save/get/clear_thread_id`; add `save/get_active_tab`, `save/get_main_msg_id`
- `potential/features/potential_pipeline/__init__.py::setup` — drop `TopicFilter`; router becomes a tab-handler container; `F.text == "💎 Потенциальные"` is the entry that flips active_tab + renders list
- `potential/features/potential_pipeline/handlers/start.py` — no `assert thread_id`, no `save_thread_id`, no `refresh_potential_work_message`. Becomes the tab-switch handler
- `potential/features/potential_pipeline/render/empty_list.py` — drop `thread_id`
- All Track A/B `enter_*_picker` handlers (`period_waiting_picker`, `coke_start_picker`, `period_reschedule_picker`, `period_cancel_flow`, `coke_stop_flow`, `analyses_picker`, `analyses_reschedule_picker`, `analyses_submit`, `analyses_cancel_flow`, `verdict_*`, `treatment_*`) — render into `main_msg_id`, no thread context
- `potential/repositories/redis_potential_session.py` — remove `save/get/clear_thread_id` + `msg_id` accessors. Strongly consider merging into `RedisTraineeSession` and deleting this file.
- `libs/dev/redis_hooks.py` — once `thread_id` is gone, the duplicate-topic bug self-resolves; still add `trainee:session:*` to `preserved_keys` so `active_tab` and `main_msg_id` survive dev reloads.
- `main.py` — drop the `setup_bot_info` topic mention if any; verify `auto_discover` still wires `potential_pipeline` (no longer needs container for topic filter, but it MAY still need container for other APP-scope deps — re-check after edits).

**4. Create (new):**
- `libs/templates/main_keyboard.py` — `main_reply_keyboard(active_tab: Literal["obzvon","potential"]) -> ReplyKeyboardMarkup`. Returns one-button keyboard with the OPPOSITE tab. `is_persistent=True`, `resize_keyboard=True`.
- `libs/services/main_message.py` (or per-feature equivalent) — thin coordinator: `render_main(tid, *, active_tab, content_text, content_kb)` → edits `main_msg_id` + sends/refreshes reply keyboard. Single place to keep "main message" semantics consistent across both tabs.
- 2 tab-switch handlers (text filter, NOT callback): `F.text == "📞 Обзвон"` (in potential router → flip + render Обзвон), `F.text == "💎 Потенциальные"` (in trainee router → flip + render Потенциальные list). They live next to feature roots so each feature owns its tab entry.

**5. Spec / rules updates (MANDATORY per rule 1.1):**
- `docs/potential/architecture.md` — rewrite §6 "Topics" → "Tabs"; update §17 (mark S5b DONE on completion); remove all `PotentialTopicService` references.
- `docs/potential/main-card.md`, `potential-list-ui.md`, `period-flow.md`, `analyses-flow.md`, `other-flow.md`, `final-flow.md`, `archive-flow.md`, `callback-flow.md`, `history.md` — replace any "topic" wording with "tab"; verify no flow assumes thread isolation.
- `docs/potential/db-schema.md` — verify (no topic mention expected).
- `docs/call/trainee/call.md` — drop "📞 Обзвон topic" mentions; describe the tab.
- `.claude/rules/middleware.md` — remove §18 (TopicFilter), rewrite §19 security checklist (drop topic-filter row, keep `PrivateChatFilter` + `ManagerAccessMiddleware`).
- `.claude/rules/handlers.md` — rewrite §28-31 (trainee /start two-topic flow, disposition triggers topic creation, webapp endpoint topic ensure) for the new tab model.
- `.claude/rules/dependency-injection.md` — drop §17-21 (TopicService providers).
- `.claude/rules/project-structure.md` — remove `libs/telegram/topics.py`, `*_topic_service.py`, `topic_service.py` providers; add `main_keyboard.py` + main-message coordinator + tab handlers.
- `.claude/rules/dev-setup.md` — remove "Threaded Mode in BotFather" requirement.
- `.claude/rules/main.md` — drop potential topic creation in lifespan section.
- `.claude/rules/templates.md` — drop §11 mention of `topic_title()` if present.
- `CLAUDE.md` — potential pipeline section: remove topic-related sentences, mention single-chat tab UX.
- `development-plan.md` — Phases S6 / S7 must be re-read and updated to reference `main_msg_id` and tab handlers instead of topic threads.

**6. Workflow (per rule 3.1):**
1. `superpowers:brainstorming` if anything in the migration is unclear (especially webhook behaviour for active_tab="potential").
2. `superpowers:writing-plans` to produce `docs/plans/2026-04-23-phase-s5b-replace-topics-with-tabs.md` with TDD steps.
3. Read the 18 mandatory skills (rule 2.1 + 2.2) IN MAIN CONTEXT and check the plan against each.
4. Implement in main context, no subagents.
5. Post-work sequence (rule 3.2) — `/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit` → `/progress`. Step 4 is the only step where subagents are required.

**Validation criteria:**
- Forum topics never created in the codebase: `git grep create_forum_topic` returns only historical references inside `docs/plans/` (no production code matches).
- `pytest tests/call_bot/ tests/libs/ tests/potential/` passes.
- Live test on dev:
  - `/start` shows EXACTLY ONE main message (the batch list, or an empty-state placeholder if no free contacts) + reply-keyboard `[💎 Потенциальные]`. NO onboarding cascade (no "Список контактов / Как звонить / После звонка"), NO service messages, NO thread separators, NO "Новая тема" placeholder.
  - Tap `[💎 Потенциальные]` → main message becomes candidate list with sorted candidates; keyboard becomes `[📞 Обзвон]`.
  - Tap `[📞 Обзвон]` → main message becomes batch list (or current contact card if one was open); keyboard becomes `[💎 Потенциальные]`.
  - uvicorn reload preserves `active_tab` + `main_msg_id` + `current_contact_id` (no chat duplication, same main message edited).
- CALL_END while `active_tab == "potential"`:
  - NO extra notification message is sent.
  - Main message (candidate list) is NOT touched.
  - On returning to `📞 Обзвон`, the contact card shows the final result + disposition buttons (state was kept up to date by the webhook).
- CALL_END while a DIFFERENT contact is open in `obzvon`: same as above (state saved, render skipped, becomes visible only when the trainee opens that specific contact).

#### Phase S6: Track C + finals (programme / not joined / archive / queue)
**Context:** All finalization paths. `[💭 Другое]` track with exclusivity rule (blocks А/Б). `[🏁 Финал]` with preconditions. Archive with auto-criteria suggestions. Return to queue with history suggestion. `PreconfirmTextInputFlow` used for archive + callback-flow.
**Bilingual UI (MANDATORY):** all mode banners (Режим 2/4/5), exclusivity popups, finale preconditions popup, archive auto-criteria `Suggestion.label` texts, callback-flow history suggestions, confirmation cards — all via `_t(ru, uz)`. The two `PreconfirmTextInputFlow` instances MUST localize both `suggestion_builder` labels AND inner `text_input` prompts.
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

### visa_bot — deleted in Phase S4c (2026-04-22)
Codebase no longer contains `visa_bot/`. Specs preserved in `docs/visa/` for the future rewrite (status banner in `docs/visa/architecture.md`).
