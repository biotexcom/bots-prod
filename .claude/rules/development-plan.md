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
- **call_bot work:** `pytest tests/call_bot/ tests/libs/` (~15s). Never run visa_bot tests during call_bot development
- **visa_bot work:** `pytest tests/visa_bot/ tests/libs/`
- **Full suite (before merge to main only):** `pytest tests/`
### 3.2 Post-work sequence (MANDATORY — never skip, never reorder)
1. `/lint` — ruff + mypy + PyCharm diagnostics, fix all issues
2. `/test-quality` — hypothesis + manual mutation analysis
3. `/audit` — complexity, dead code, security, typing, error handling
4. `/pr-review-toolkit:review-pr` — multi-agent diff review
5. `/commit` — commit the result
6. `/progress` — update PROGRESS.md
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
New pipeline package `potential/` alongside `call_bot/` and `visa_bot/`. Full architecture: `docs/potential/architecture.md`. Business specs: `docs/potential/*.md`.

**All phases commit to `master` only.** No deploy tags, no `main` merges during development. Production deploy is decided separately, outside this plan.

**State persistence rule (MANDATORY — all potential phases):** every piece of per-user / per-session state (FSM data, flow-in-progress data, session fields, caches with semantic meaning, locks, counters) lives in Redis. Zero in-memory module-level dicts or sets holding user data. Bot restart must NOT lose any in-progress trainee flow. aiogram FSM uses `RedisStorage`; custom state uses `Redis` Hash/String keys with explicit key schemas. Only truly transient process-local state is allowed in memory: `asyncio.Task` strong-reference sets (`_pending: set[Task]` with `add_done_callback(set.discard)`) and TTLCaches where the cache miss is acceptable post-restart (e.g. denied-user lookup cache).

**Bilingual UI rule (MANDATORY — all potential phases S1b-S7):** every UI-text the trainee sees — topic titles, message bodies, button labels, placeholders, popups, hints, auto-criteria suggestions — MUST go through `libs.i18n._t(ru, uz)`. The language is picked from `_lang_var` ContextVar (set by `LangMiddleware` from `event.from_user.language_code`, default `ru`). Hardcoded Russian strings in `potential/` are forbidden except: persisted values (event_type, reason_code, FilterCategory — stability rule PM-1), log event names (snake_case), exception messages, code comments/docstrings. Existing enum values (City, BloodType) use the `_city_display()`/`_blood_type_display()` helpers in `libs/i18n.py`. Every templates file MUST have at least one test that asserts the UZ branch via `_lang_var.set("uz")`. See `docs/potential/architecture.md §0` for full details.

#### Phase S4b: Align potential with call_bot router pattern — DONE (2026-04-22)
Implementation plan: `docs/plans/2026-04-22-phase-s4b-align-potential-router-pattern.md`. See PROGRESS.md for summary.

**Context (historical):** Phase S4 shipped Track A handlers using a non-standard wiring pattern. Three concrete problems:

1. **Security gap.** `potential/features/potential_pipeline/__init__.py::setup()` creates a bare router without any access middleware. Any Telegram user can craft a `PotCard` / `PeriodSub` callback and hit DB-writing handlers. `call_bot/features/trainee/__init__.py::setup()` has `ManagerAccessMiddleware`; potential is missing it entirely.
2. **Isolation gap.** `TopicFilter` exists in `libs/telegram/filters.py` (built in S1b, unit-tested) but is NOT wired in potential. A trainee writing in the "📞 Обзвон" topic leaks events into the potential router. Also no `F.chat.type == PRIVATE` filter — events from supergroups could reach the router.
3. **Non-standard wiring.** S4 introduced `wire_track_a(dp, container)` called from `main.py` lifespan AFTER Dishka setup, because `libs/flows/` constructors take closure-based `on_save` / `cancel_to` that can't `@inject` REQUEST-scope services. Feature setup is split across `auto_discover()` (normal path) and `lifespan` (Track A path), breaking symmetry with call_bot.

**Reference (target) patterns — MUST be read before writing the plan:**
- `call_bot/features/trainee/__init__.py` — `setup()` with `ManagerAccessMiddleware` + `PrivateChatFilter` + `register_all`.
- `call_bot/features/trainee/handlers/__init__.py` — `register_all` includes all sub-routers in one place; `ContentFilterMiddleware` attached per sub-router that accepts messages.
- `call_bot/features/topic/__init__.py` — `setup()` with `TopicAccessMiddleware` + `ContentFilterMiddleware` with FSM-state rules.
- `.claude/rules/middleware.md §19` — security checklist for feature routers.
- `.claude/rules/handlers.md §37` — libs/flows consumer contract (consumer owns SAVE/CANCEL via `@inject`).
- `.claude/rules/main.md` — boot order (`auto_discover(container)` async, called from lifespan after Dishka setup).
- `.claude/rules/templates.md §12` — libs/templates organization per middleware.

**Goal:** Unified wiring pattern across call_bot and potential. `libs/flows/` stays in `libs/` (visa_bot will reuse it). All Track A business logic (compute_track_a, PeriodService, renderers, templates, PM-S4-1..10 guard-rails) preserved.

**Deliverables (target end state):**

1. **`libs/telegram/filters.py`** — add `PrivateChatFilter(BaseFilter)` that passes when event is 1-on-1 DM (checks `chat.type == ChatType.PRIVATE` for Message, `message.chat.type` for CallbackQuery, False for InaccessibleMessage).

2. **`libs/templates/`** reorganized by middleware (per `.claude/rules/templates.md §12`):
   - `libs/templates/manager_access.py::ManagerAccessTemplates` — `no_access`, `deactivated` bilingual.
   - `libs/templates/content_filter.py::ContentFilterTemplates` — `use_menu_buttons`, `send_text` bilingual.
   - `libs/templates/topic.py::TopicTemplates` — existing 3 methods, adds uz translations (currently ru-only).

3. **Delete `call_bot/features/trainee/templates/access.py`** (duplicate). Update:
   - `call_bot/features/trainee/templates/__init__.py` — remove `AccessTemplates` re-export.
   - `call_bot/features/trainee/__init__.py` — import `ManagerAccessTemplates` from libs; replace inline `F.chat.type == PRIVATE` with `PrivateChatFilter()`.
   - `call_bot/features/trainee/handlers/__init__.py` — import `ContentFilterTemplates.use_menu_buttons` from libs instead of `AccessTemplates.text_only()`.
   - `tests/call_bot/features/trainee/test_templates.py` — remove `TestAccessTemplates` class (tests migrate to `tests/libs/templates/`).

4. **`libs/flows/text_input_llm.py`** contract change:
   - Remove `on_save`, `cancel_to` fields from `TextInputLLMConfig`.
   - Remove constructor `llm=` kwarg. Add `@inject` decorator to the internal `_on_input` handler and receive `llm: FromDishka[LLMNormalizer]` as a parameter (Dishka aiogram middleware opens REQUEST scope per update; `LLMNormalizer` is APP-scope per `.claude/rules/dependency-injection.md §21`).
   - Delete existing `_on_save_llm` (lines ~256–277), `_on_save_manual` (lines ~344–363), and `_on_cancel` (lines ~373–396) handlers from `libs/flows/text_input_llm.py`. Keep `_on_entry`, `_on_input`, `_on_edit_to_manual`, `_on_manual_input`, `_on_manual_edit_back`.
   - Expose `build_save_context(cb: CallbackQuery, state: FSMContext, entity_id_key: str = "contact_id") -> SaveContext` as a public module-level helper for consumers (re-uses the current inline SaveContext construction from `_on_save_llm`/`_on_save_manual`).
   - Constructor result: FSM transitions only (entry → waiting_input → waiting_confirm; waiting_confirm EDIT → waiting_manual → waiting_manual_confirm). Consumer registers SAVE (both `waiting_confirm` + `waiting_manual_confirm` via `StateFilter(...)` OR — one handler for both) and CANCEL (no state filter — ловит в любом состоянии этого SG; scoping даётся тем что consumer parent router обслуживает только одну `StatesGroup`).

5. **`libs/flows/date_picker.py`** contract change:
   - Remove `on_selected`, `cancel_to` fields from `DatePickerConfig`.
   - Delete existing `_on_calendar_step` (lines ~126–156) and `_on_cancel` (lines ~158–169) handlers. Keep `_on_entry` (for filter-based entries like `entry_filter=SomeCb.filter(...)`); handlers that use direct entry like `enter_period_picker(cb, state, contact_id)` bypass `_on_entry` entirely — that's fine.
   - Rename private `_build_calendar(lang)` → public `build_calendar(lang)` and export it. Consumer's day-select handler needs it to call `process_selection`.
   - Expose `build_date_context(cb: CallbackQuery, state: FSMContext, entity_id_key: str = "contact_id") -> tuple[int, int, int]` returning `(telegram_id, entity_id, entry_msg_id)`.
   - **Calendar handler split rule (CRITICAL):** `SimpleCalendarCallback.filter()` matches BOTH month-nav AND day-select events — `SimpleCalendar.process_selection()` distinguishes via the `selected: bool` return. Because aiogram stops propagation on the first matching handler, consumer must register ONE handler that handles BOTH cases (nav: return early after `process_selection`; day-select: run business logic). **libs/flows/date_picker.py must NOT register any `SimpleCalendarCallback.filter()` handler after S4b** — doing so would consume the event before the consumer's handler sees it.
   - Consumer pattern:
     ```python
     @parent.callback_query(
         StateFilter(XxxPickerSG.waiting_date),
         SimpleCalendarCallback.filter(),
     )
     @inject
     async def on_day_select(
         cb: CallbackQuery,
         callback_data: SimpleCalendarCallback,
         state: FSMContext,
         saver: FromDishka[PeriodWaitingSaver],
         card_fetcher: FromDishka[CardFetcher],
         bot: FromDishka[Bot],
     ) -> None:
         calendar = build_calendar(_lang_var.get())
         selected, chosen = await calendar.process_selection(cb, callback_data)
         if not selected:
             return  # month-nav handled by process_selection side-effects
         telegram_id, entity_id, entry_msg_id = await build_date_context(cb, state)
         await state.clear()  # PM-S3-4
         await saver.save_waiting_period(...)
         # fetch card + fire_and_forget_card_render
     ```
   - CANCEL handler in consumer (one per flow router, mirrors text_input_llm CANCEL):
     ```python
     @parent.callback_query(
         StateFilter(XxxPickerSG.waiting_date),
         FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
     )
     @inject
     async def on_cancel(cb: CallbackQuery, state: FSMContext, ...) -> None:
         _telegram_id, entity_id, entry_msg_id = await build_date_context(cb, state)
         await state.set_state(None)  # PM-S4-3
         # re-render sub-card or main card
     ```

6. **`libs/flows/preconfirm.py`** contract change:
   - Remove `on_suggestion_picked`, `cancel_to` fields from `PreconfirmConfig`. `text_input: TextInputLLMConfig` stays.
   - Remove constructor `llm=` kwarg (nested `create_text_input_llm_router(config.text_input)` no longer takes `llm=` either per #4).
   - Delete `_on_pick` (lines ~183–223) and `_on_cancel_step0` (lines ~262–273) handlers. Keep `_on_entry` and `_on_manual_fallthrough`.
   - Expose `build_suggestion_context(cb, state, callback_data, entity_id_key="contact_id") -> tuple[SaveContext, Suggestion]` helper (unpacks persisted suggestion list by `callback_data.idx`, builds `SaveContext` + `Suggestion`).
   - Consumer registers:
     - `@parent.callback_query(StateFilter(XxxSG.step0_suggestions), SugCb.filter(F.action == _SugAction.PICK)) @inject async def on_pick(cb, callback_data, state, ...)` — uses `build_suggestion_context`, then `state.clear()`, then business logic.
     - `@parent.callback_query(StateFilter(XxxSG.step0_suggestions), FlowStepCb.filter(F.step == FlowStepAction.CANCEL)) @inject async def on_cancel_step0(...)` — `state.clear()`, re-render parent card.
   - The inner `text_input_llm` consumer handlers (SAVE on `waiting_confirm` + `waiting_manual_confirm`, CANCEL anywhere) are registered on the SAME parent router per #4 contract — `step0_suggestions` CANCEL is a separate state and must not conflict.

7. **`libs/flows/` tests rewritten** — test only FSM transitions + LLM-via-@inject fixture.

8. **5 Track A flow modules rewritten** as `create_xxx_router() -> Router` (no arguments, replacing current `build_router(...)` with kwargs in `potential/features/potential_pipeline/handlers/track_a/*.py`). Each registers libs/flows FSM constructor + its own `@inject`-decorated SAVE/CANCEL handlers:
   - `create_period_waiting_router()` — DatePicker FSM + @inject day-select handler → `PeriodWaitingSaver.save_waiting_period` + re-render main card; @inject CANCEL → re-render main card. Public `enter_period_picker(callback, state, contact_id)` (currently in `period_waiting_picker.py`) is PRESERVED — it's called directly by `handle_period_entry` dispatcher for EMPTY/CLOSED_* states (not via `entry_filter`). It sets FSM state to `PeriodWaitingPickerSG.waiting_date` and edits the card message to the calendar keyboard; subsequent `SimpleCalendarCallback` events land in the consumer's day-select handler.
   - `create_coke_start_router()` — DatePicker FSM + @inject day-select → `CokeStartTransition.start_coke_from_waiting` + re-render; @inject CANCEL → re-render sub-period.
   - `create_period_reschedule_router()` — similar → `PeriodReschedule.reschedule_waiting` + re-render sub-period.
   - `create_period_cancel_router()` — TextInputLLM FSM + @inject SAVE (on both `waiting_confirm` + `waiting_manual_confirm` states, `FlowStepCb.filter(F.step == SAVE)`) → `PeriodCanceller.cancel_waiting_period` + re-render main card; @inject CANCEL → re-render sub-period. The @inject handler uses `build_save_context` helper.
   - `create_coke_stop_router()` — analogous → `CokeStopper.stop_coke`.
   All @inject handlers call `state.clear()` before business logic (PM-S3-4) or `state.set_state(None)` on cancel (PM-S4-3 preserves FSM data for subsequent sub-card clicks).

9. **`potential/features/potential_pipeline/handlers/__init__.py::register_all(router)`** — after refactor includes: existing `create_start_router()` + `create_list_router()` + `create_card_router()` (no change) AND 6 Track A sub-routers (5 flow routers + 1 sub-card buttons). Pattern mirrors `call_bot/features/trainee/handlers/__init__.py`.
   - ContentFilterMiddleware attached via `.message.outer_middleware(mw)` (message-only, NOT callback) ONLY on routers with message handlers: `create_period_cancel_router()` + `create_coke_stop_router()`. Other Track A routers (period_waiting_picker, coke_start_picker, period_reschedule_picker, sub_card_buttons) are callback-only — no ContentFilterMiddleware.
   - Rules must cover EVERY FSM state in the sub-router that accepts text input. For `create_period_cancel_router()` (FSM `PeriodCancelSG` with `waiting_input` + `waiting_manual`):
     ```python
     content_mw = ContentFilterMiddleware(
         rules={
             PeriodCancelSG.waiting_input.state: ContentRule(
                 frozenset({"text"}),
                 ContentFilterTemplates.send_text(),
             ),
             PeriodCancelSG.waiting_manual.state: ContentRule(
                 frozenset({"text"}),
                 ContentFilterTemplates.send_text(),
             ),
         },
         default_msg=ContentFilterTemplates.use_menu_buttons(),
     )
     period_cancel_router = create_period_cancel_router()
     period_cancel_router.message.outer_middleware(content_mw)
     router.include_router(period_cancel_router)
     ```
   - Same pattern for `create_coke_stop_router()` with its own `CokeStopSG` states. Default `use_menu_buttons` catches non-text inputs in non-waiting_* states.
   - **DO NOT** attach ContentFilterMiddleware on the parent `potential_pipeline` router — callbacks and /start must pass through untouched.

10. **`potential/features/potential_pipeline/__init__.py::setup(container)`** — becomes async, mirrors `call_bot/features/trainee/__init__.py::setup()`:
    - Resolve `session = await container.get(RedisPotentialSession)` once.
    - `ManagerAccessMiddleware` (no_access + deactivated from `ManagerAccessTemplates`, `allowed_roles=frozenset({ManagerRole.TRAINEE})`, `data_key="trainee"`) on `router.message.outer_middleware` + `router.callback_query.outer_middleware`.
    - `PrivateChatFilter()` on `router.message.filter` + `router.callback_query.filter`.
    - `TopicFilter(reader=session.get_thread_id)` on both `.filter()` observers.
    - Call `register_all(router)`.

11. **`auto_discover` chain becomes async + takes container:**
    - `call_bot/features/__init__.py::auto_discover(container: AsyncContainer)` — async wrapper; call_bot's `setup()` stays sync without params (discovery will just not pass container to it).
    - `visa_bot/features/__init__.py::auto_discover(container: AsyncContainer)` — same (visa `setup()` stays sync without params).
    - `potential/features/__init__.py::auto_discover(container: AsyncContainer)` — async; potential's `setup(container)` becomes async with param.
    - `libs/common/discovery.py::discover_routers(package_path, package_name, priority, container: AsyncContainer | None = None)` — async. Introspection rule: `sig = inspect.signature(setup_fn); result = setup_fn(container) if sig.parameters else setup_fn(); router = await result if inspect.iscoroutine(result) else result`. Supports 4 combinations: `setup()` sync, `setup(c)` sync, `async setup()`, `async setup(c)`.
    - Tests: `tests/libs/common/test_discovery.py` — add cases covering all 4 combinations + sort-by-priority.

12. **`main.py` lifespan — remove internal `auto_discover` from `create_dp`:**
    - `create_dp(storage)` currently calls `discover_call_features() / discover_visa_features() / discover_potential_features()` inside (lines 72-77) — remove that `for ... dp.include_router(...)` block entirely. `create_dp()` returns a Dispatcher with middleware only, no feature routers.
    - `create_dp()` signature stays `create_dp(storage: BaseStorage) -> Dispatcher` (no container dependency — still called as plain factory, still no Dishka bootstrap).
    - In `lifespan()` AFTER `setup_dishka_aiogram(container=container, router=dp, auto_inject=True)`:
      ```python
      for r in chain(
          await discover_call_features(container),
          await discover_visa_features(container),
          await discover_potential_features(container),
      ):
          dp.include_router(r)
      ```
    - Remove `from potential.features.potential_pipeline.handlers.track_a.assembly import wire_track_a` import and `await wire_track_a(dp, container)` call (lines 117-121).
    - Order is significant: `dp.emit_startup(...)` runs AFTER include_router so router `@startup()` hooks fire on fully-wired router tree.

13. **Delete files:**
    - `potential/features/potential_pipeline/handlers/track_a/assembly.py` (wire_track_a no longer needed).
    - `call_bot/features/trainee/templates/access.py` (duplicate).

14. **Update S4 tests:**
    - 5 Track A flow module tests — adapt to new `create_xxx_router()` no-args signature.
    - Handler tests that relied on closure-based on_save → rewrite as @inject handler tests via `MockTelegramBot` + `PotentialMockHolder` (already has `period_service` mock).
    - `tests/libs/flows/*` — update for new contract (no on_save/cancel_to in configs).

15. **Update specs:**
    - `docs/potential/architecture.md` §17 — mark S4b DONE after implementation; update §3.3 (libs/flows contract changed: consumer registers SAVE/CANCEL with @inject).
    - `.claude/rules/project-structure.md` — add `libs/templates/manager_access.py` + `content_filter.py` + `libs/telegram/filters.py::PrivateChatFilter`; remove `potential/features/potential_pipeline/handlers/track_a/assembly.py` + `call_bot/features/trainee/templates/access.py`.
    - `.claude/rules/dependency-injection.md` §22 — simplify: `PeriodServiceProvider` REQUEST scope; no lifespan wiring tricks.
    - `.claude/rules/handlers.md` §34-36 — update Track A pattern descriptions to match new wiring (no wire_track_a; `setup()` includes all sub-routers).
    - `PROGRESS.md` — add Phase S4b entry (created/modified files, how it works, key decisions, test results).

**Constraints — MUST NOT break:**
- `compute_track_a` event fold — identical signature and behavior.
- `PeriodService` 6 methods + 6 narrow Protocols — unchanged.
- Renderers (`track_a_line`, `sub_period`, `sub_coke`, `main_card`, `formatting`) — unchanged.
- Templates (`period_templates.py`) — unchanged.
- Events written to `candidate_events` — identical payloads.
- PM-S4-1..10 guard-rails — ALL preserved:
  - PM-S4-1: `OnSelected` / `CancelTo` signatures with `entity_id` — now the consumer-registered @inject handler receives entity_id from `build_save_context` / `build_date_context`.
  - PM-S4-3: cancel paths use `state.set_state(None)`, not `state.clear()` — consumer-registered CANCEL handler does this.
  - PM-S4-5 / PM-S4-6: FK/ContactNotFound races unhandled by design — middleware logs, trainee sees no error.
  - PM-S4-7..10: unchanged (repo-level + service docstrings).
- Test count ≥ 1699 (current Phase S4 baseline per `docs/potential/architecture.md §17.6`) after refactor. Expect some delta (libs/flows tests rewrite might drop a few; new `PrivateChatFilter` + discovery tests add a few) — final count may be slightly above or below 1699, but no net loss of behavioural coverage.

**Task breakdown (plan writer expands into TDD steps):**
1. Create `libs/templates/manager_access.py` (`ManagerAccessTemplates.no_access / deactivated`, bilingual via `_t`) + `libs/templates/content_filter.py` (`ContentFilterTemplates.use_menu_buttons / send_text`, bilingual). Move the texts from current `call_bot/features/trainee/templates/access.py` (ru+uz copies) into libs, keeping them verbatim.
2. Update `libs/templates/topic.py::TopicTemplates` — add `uz` branch to all 3 methods (`no_access`, `use_menu_buttons`, `cleared`) via `_t(ru=..., uz=...)`; currently Russian-only.
3. Add `PrivateChatFilter(BaseFilter)` to `libs/telegram/filters.py` (checks `ChatType.PRIVATE` for `Message` and `callback.message.chat.type` for `CallbackQuery`; returns `False` for `InaccessibleMessage` or `callback.message is None`). Unit tests in `tests/libs/telegram/test_private_chat_filter.py`.
4. Delete `call_bot/features/trainee/templates/access.py`; in `call_bot/features/trainee/templates/__init__.py` remove `AccessTemplates` re-export; update `call_bot/features/trainee/__init__.py` (import `ManagerAccessTemplates` from libs + use `PrivateChatFilter` instead of inline `F.chat.type == PRIVATE`); update `call_bot/features/trainee/handlers/__init__.py` (`ContentFilterTemplates.use_menu_buttons()` instead of `AccessTemplates.text_only()`); remove `TestAccessTemplates` class in `tests/call_bot/features/trainee/test_templates.py` (migrate to `tests/libs/templates/test_manager_access.py` + `test_content_filter.py` + `test_topic.py` with uz branch assertions).
5. Refactor `libs/flows/text_input_llm.py` per deliverable #4: delete `_on_save_llm` / `_on_save_manual` / `_on_cancel`; remove `on_save` / `cancel_to` from `TextInputLLMConfig`; remove `llm=` kwarg from `create_text_input_llm_router`; add `@inject` + `FromDishka[LLMNormalizer]` param on `_on_input`; export `build_save_context` helper.
6. Refactor `libs/flows/date_picker.py` per deliverable #5: delete `_on_calendar_step` + `_on_cancel`; remove `on_selected` / `cancel_to` from `DatePickerConfig`; rename `_build_calendar` → `build_calendar` (public); export `build_date_context` helper.
7. Refactor `libs/flows/preconfirm.py` per deliverable #6: delete `_on_pick` + `_on_cancel_step0`; remove `on_suggestion_picked` / `cancel_to` from `PreconfirmConfig`; remove `llm=` kwarg; export `build_suggestion_context` helper.
8. Rewrite `tests/libs/flows/*` for new contract — only FSM transitions, LLM as `FromDishka` via test DI; NO on_save/cancel_to/on_selected/on_suggestion_picked fixtures; add tests asserting libs/flows does NOT register SAVE/CANCEL/PICK/day-select handlers (regression guard against accidentally re-adding).
9. Rewrite 5 Track A flow modules (`period_waiting_picker.py`, `coke_start_picker.py`, `period_reschedule_picker.py`, `period_cancel_flow.py`, `coke_stop_flow.py`) as `create_xxx_router() -> Router` (no args). Each constructs its libs/flows config with FSM-only fields, includes the libs/flows sub-router, then registers `@inject`-decorated SAVE/CANCEL (for text-input flows) or day-select/CANCEL (for date-picker flows) on the parent. PM-S3-4 `state.clear()` before business in SAVE; PM-S4-3 `state.set_state(None)` in CANCEL. Preserve public `enter_period_picker` in `period_waiting_picker.py`.
10. Update `potential/features/potential_pipeline/handlers/__init__.py::register_all`: include `create_start_router()`, `create_list_router()`, `create_card_router()` (unchanged), plus 5 Track A flow routers + `create_sub_card_buttons_router()`. Build ContentFilterMiddleware per deliverable #9 (rules keyed by `XxxSG.waiting_input.state` / `XxxSG.waiting_manual.state` with `send_text` reply; default `use_menu_buttons`) and attach via `.message.outer_middleware(...)` ONLY on `period_cancel_router` + `coke_stop_router`.
11. Rewrite `potential/features/potential_pipeline/__init__.py::setup(container: AsyncContainer) -> Router` — async; mirror `call_bot/features/trainee/__init__.py` structure: `session = await container.get(RedisPotentialSession)` → `ManagerAccessMiddleware` on both `router.message.outer_middleware` + `router.callback_query.outer_middleware` with `allowed_roles=frozenset({ManagerRole.TRAINEE})` and `data_key="trainee"` → `PrivateChatFilter()` on both `.filter()` observers → `TopicFilter(reader=session.get_thread_id)` on both → `register_all(router)`.
12. Make `libs/common/discovery.py::discover_routers` async with optional `container` param; introspect `setup()` signature (zero-arg vs one-arg) AND `inspect.iscoroutine(result)` for sync-vs-async; unit tests for all 4 combinations.
13. Make `auto_discover(container)` async in `call_bot/features/__init__.py`, `visa_bot/features/__init__.py`, `potential/features/__init__.py` — all delegate to `await discover_routers(..., container=container)`.
14. Update `main.py`:
    - Remove `for feature_router in chain(discover_*_features(), ...): dp.include_router(...)` block from `create_dp()`.
    - Remove `wire_track_a` import + `await wire_track_a(dp, container)` call from lifespan.
    - After `setup_dishka_aiogram(container=container, router=dp, auto_inject=True)`, add the async discover-and-include loop (see deliverable #12).
15. Delete files: `potential/features/potential_pipeline/handlers/track_a/assembly.py`.
16. Update S4 tests for new router shape: `tests/potential/features/potential_pipeline/handlers/track_a/test_*.py` — tests currently call `build_router(saver=mock, card_fetcher=mock, ...)`; rewrite to use `create_xxx_router()` + feed the `MockTelegramBot` + `PotentialMockHolder` (the mock holder already has `period_service` — reuse) + `PotentialTestProvider` to exercise @inject SAVE/CANCEL. Expect to touch all 7 track_a test files (~780 lines total per `wc -l`).
17. Update specs + rules + architecture + PROGRESS.md per deliverable #15.
18. Run full post-work sequence (/lint → /test-quality → /audit → /pr-review-toolkit:review-pr → /commit → /progress).

#### Phase S4c: Major cleanup — owner UI + recorder + visa_bot + dead libs + deployment flatten
**Context:** Single large cleanup phase (replacing the original split S4c+S4d) covering four independent but related deletions. Grouped together because (a) they're all "delete code, no behavioural change for call_bot trainee or potential runtime", (b) doing them in one pass avoids the intermediate broken-build state where libs/ shared utils are still referenced by about-to-be-deleted consumers, (c) one post-work cycle saves time. Execution is ordered by sub-phase (A → B → C → D → E → F → G) so at each checkpoint the build compiles.

Drivers:
- Business decision (memory `project_trainee_role_google_sheets_removal`, 2026-04-19): trainee is the only role with bot UI. Owner/manager rows managed directly in DB.
- Product decision: `visa_bot` will be rewritten from scratch. Keep `docs/visa/` as specs for the future rewrite.
- Unitalk audio recorder (`unitalk_recorder/`) no longer used on trainee laptops.
- Single bot now — `deployment/call-bot/` nesting is unnecessary.

**Verified scope (grep at planning time — re-verify in step 1 of TDD):**
- `visa_bot` USES `libs.common.provide_menu`, `libs.common.clear_handler`, `libs.middleware.feature.topic_access::TopicAccessMiddleware` — after visa deletion these become dead.
- `CallPassportRecognizer` is call_bot-only (visa_bot has its own `VisaPassportRecognizer`) → deleted with owner topic.
- `libs/ocr/` (TextractService, GeminiService, OcrPipeline) — after call_bot/topic + visa_bot deletion: zero consumers → dead. Note: `libs/ocr/gemini_service.py` is OCR-specific; `potential/services/llm_normalizer.py::GeminiLLMNormalizer` uses `from google import genai` DIRECTLY, NOT via libs/ocr → keep google-genai dep.
- `db/seeds/dev_data.sql` has zero Python references (grep empty) → safe to delete.
- `call_bot/api/routes/call_events.py` + `call_new.py` exist solely to feed `unitalk_recorder` via SSE → delete with recorder. `publish_call_event()` calls in `call_end.py:13,173` + `call_answer.py:13,63` also drop (recorder gone).
- `call_bot/services/import_service.py` + `call_bot/providers/import_.py` — only consumer is owner CSV upload handler → dead after S4c sub-phase A.
- `email_validator` dep — only consumer is `call_bot/features/topic/handlers/add_trainee/get_email.py` → orphan after owner removal.
- `aiogram_dialog` dep — only consumers are `tests/call_bot/scenarios/test_manager_flow.py` (owner scenario, will be deleted) + `tests/call_bot/test_integration_smoke.py` (smoke test, audit: if owner-flow-specific → delete, else strip `aiogram_dialog` usage). After both → orphan dep.
- `boto3` / `Pillow` / `botocore` — all 3 consumers are in `libs/ocr/` / `libs/providers/ocr.py` → orphan after sub-phase E deletion.
- `boto3-stubs` + `types-boto3` (dev deps) — orphan after boto3 removal.
- `supabase` dep + `Settings.supabase_url / supabase_key` + `InfraProvider.get_supabase` + `tests/conftest.py::supabase` fixture — only visa_bot repos consumed → orphan after visa deletion.
- `aws_textract_access_key_id / secret_access_key / region_name` Settings fields (libs/config.py:82-84) — only `TextractService` consumed them → delete with libs/ocr.
- `CallBotConfig.sse_secret` (libs/config.py:37) — only consumer is `call_events.py` which is being deleted.
- `gemini_api_key` Settings field — KEEP (still consumed by `potential/providers/llm_normalizer.py:24`).
- `call.topic_group_id` / `call.topic_id` — audit in sub-phase A: delete if only owner handlers consumed.
- `ManagerBulkWriter` / `ManagerBulkDeleter` / `ManagerActiveWriter` protocols — audit in sub-phase A: delete if only owner add_trainee/clear/activate/deactivate handlers consumed.

**Goal:** Single-bot codebase (call_bot + shared potential). All owner UI, recorder infra, visa_bot code, and now-dead libs/ shared utils removed. `deployment/` flattened. `docs/visa/` kept as specs for future rewrite with a status banner.

**Deliverables (target end state):**

**Verified cross-references (grep at planning time — re-verify in TDD step 1):**
- `main.py:42-43` imports `from visa_bot.features import auto_discover as discover_visa_features` + `from visa_bot.providers import get_all_providers as get_visa_providers` — both removed.
- `call_bot/api/routes/call_new.py:9` imports `publish_call_event` from `call_events.py` — `call_new.py` + `call_events.py` both delete (recorder-only).
- `libs/ocr/*`, `libs/providers/ocr.py::OcrInfraProvider` — after S4c call_bot has no OCR import; visa_bot is the only remaining user → dead after this phase.
- `libs.common.provide_menu` — only `visa_bot/features/topic/__init__.py` imports it → dead.
- `libs.common.clear_handler` — only `visa_bot/features/topic/handlers/__init__.py` imports it → dead.
- `libs.middleware.feature.topic_access::TopicAccessMiddleware` — only visa_bot uses it (call_bot lost it in S4c) → dead.
- `libs/providers/infra.py::InfraProvider.get_supabase` + `Settings.supabase_url / supabase_key` + `tests/conftest.py::supabase` fixture + `pyproject.toml::supabase>=2.28.0` dep — Supabase AsyncClient only served visa_bot repos → dead.
- `tests/libs/ocr/*` — tests for dead OCR code.
- `tests/libs/common/test_provide_menu*.py` + `test_clear_handler.py` — tests for dead code.
- `tests/libs/middleware/test_topic_access*` (if exists) — tests for dead code.

**Goal:** Codebase collapsed to single-bot (call_bot + shared potential) + specs-only visa directory. Dead shared code in `libs/` removed. Deployment and CI paths updated.

**Deliverables (target end state):**

##### A. call_bot owner UI removal (MUST run first — other sub-phases depend on it)

A1. **Delete directories:**
   - `call_bot/features/topic/` — entire package (handlers/, templates/, provide_menu.py, menu.py, callbacks.py, states.py, __init__.py).
   - `tests/call_bot/features/topic/` — all tests for owner topic.
   - `db/seeds/` (+ `dev_data.sql`) — zero Python consumers confirmed.

A2. **Delete call_bot files (no consumers outside owner topic):**
   - `call_bot/services/passport_ocr.py` (`CallPassportRecognizer`).
   - `call_bot/providers/ocr.py` (`OcrProvider`).
   - `call_bot/models/ocr.py::CallPassportResult`.
   - `call_bot/services/import_service.py` (`ImportService` — only consumer is owner CSV upload).
   - `call_bot/providers/import_.py` (`ImportProvider`).
   - `tests/call_bot/services/test_passport_ocr.py`.
   - `tests/call_bot/services/test_import_service.py` if exists (grep to verify).

A3. **Clean `call_bot/services/protocols.py`** — remove `PassportRecognizer` + `CsvImporter` protocols. Verify zero other consumers via `grep "PassportRecognizer\|CsvImporter" --include="*.py"` returning only deleted files.

A4. **Clean `call_bot/repositories/protocols.py` + `libs/repositories/protocols.py`** — audit `ManagerBulkWriter`, `ManagerBulkDeleter`, `ManagerActiveWriter` (used by owner add_trainee / clear / activate / deactivate handlers). Delete protocols + corresponding methods from `call_bot/repositories/manager_repo.py` if grep confirms zero consumers outside owner topic. Keep `ManagerAuthChecker`, `ManagerRoleReader`, `ManagerListReader` (used by `ManagerAccessMiddleware` + potential phases). Grep: `grep -rn "ManagerBulkWriter\|ManagerBulkDeleter\|ManagerActiveWriter" --include="*.py" | grep -v test_ | grep -v topic/`.

A5. **Clean `call_bot/providers/manager.py::ManagerProvider`** — remove dropped protocols from `AnyOf[...]` alias. Keep 3 read protocols + `ManagerRepository`.

A6. **Clean `call_bot/providers/__init__.py::get_all_providers()`** — remove `OcrProvider`, `ImportProvider` from returned set.

A7. **Clean `libs/config.py::CallBotConfig`** — delete `topic_group_id` + `topic_id` fields if grep confirms only owner handlers read them (verify `grep -rn "\.topic_group_id\|\.topic_id" --include="*.py" | grep -v error_topic | grep -v test_ | grep -v topic/`). Keep `error_topic_group_id` + `error_topic_id` (used by `setup_telegram_error_handler`). Update `.env.example` / `.env` / `.env.test` accordingly.

A8. **Delete `call_bot/ngrok_tunnel.py`** if ngrok was only used by owner webhook setup (grep). Currently `main.py` dev lifespan uses it — keep if trainee dev still wants ngrok; drop if only owner workflow needed it.

A9. **`tests/call_bot/scenarios/test_manager_flow.py`** — delete (owner scenario test, 841 lines).

A10. **`tests/call_bot/scenarios/test_topic_flow.py`** — delete (owner topic scenario test).

A11. **`tests/call_bot/services/test_import_service.py` + `test_import_service_hypothesis.py`** — delete (ImportService deleted in A2).

A12. **`tests/call_bot/test_integration_smoke.py`** — audit. If tests owner flow → delete. If tests trainee smoke path → keep and strip any owner-flow-only fixtures/assertions.

A13. **Top-level cruft** — delete unrelated root files:
   - `test_contacts.csv` — sample CSV for owner upload (owner removed).
   - `visa_flows_ukraine.md` — visa doc at project root (unused; grep-confirmed zero references in active code).
   - `crm-card-navigation.md` — stale CRM card design doc (not referenced anywhere).

A14. **`docs/call/topic/`** — empty directory after owner UI removal. Delete.

A15. **`docs/call/system/auto-transcription.md`** — spec for "автотранскрипция автоответчика" feature that depends on `unitalk_recorder` (records audio → Gemini transcribes → auto-picks disposition). With recorder gone, feature is unbuildable. Delete spec.

A16. **KEEP (explicit decisions from planning discussion, do NOT delete):**
   - `call_bot/models/contact_trash.py` + `tests/call_bot/models/test_contact_trash.py` — Pydantic model is currently orphan (no read-path uses it), but kept as a scaffold for future admin-archive read functionality. Grep confirms zero production consumers.
   - `call_bot/ngrok_tunnel.py` — dev-only webhook tunnel, still used by `main.py` dev lifespan for local webhook testing.
   - `contacts/*.csv` directory — production lead data snapshots, not imported from code but kept as historical artifact.
   - `docs/call/system/call-log.md` — spec for DB call_log table, stays as trainee-facing documentation.

##### 1. Deployment flatten

1. Move contents of `deployment/call-bot/*` up one level:
   - `deployment/call-bot/Dockerfile` → `deployment/Dockerfile`
   - `deployment/call-bot/compose.yaml` → `deployment/compose.yaml`
   - `deployment/call-bot/Caddyfile` → `deployment/Caddyfile`
   - `deployment/call-bot/watchdog/` → `deployment/watchdog/`
   - `deployment/call-bot/backup/` → `deployment/backup/`
2. Delete now-empty `deployment/call-bot/` directory.
3. Update `.github/workflows/deploy.yml` — replace every `deployment/call-bot/<file>` path with `deployment/<file>`. Specific lines to edit (verify with grep before touching):
   - Line 77: `file: deployment/call-bot/Dockerfile` → `file: deployment/Dockerfile`
   - Line 99: `deployment/call-bot` → `deployment`
   - Line 107: `source: deployment/call-bot/compose.yaml,deployment/call-bot/Caddyfile,deployment/call-bot/watchdog/watchdog.py,deployment/call-bot/watchdog/Dockerfile,deployment/call-bot/backup/backup.sh,deployment/call-bot/backup/restore-test.sh` → replace all with `deployment/` prefix.
4. `deployment/Dockerfile` — verify COPY paths are root-relative (they reference `.` context root at project top); should need zero edits but grep for `call-bot` inside Dockerfile as a safety check.
5. `deployment/compose.yaml` — grep for `call-bot/` or `./call-bot/` volume/bind paths; update.
6. `deployment/watchdog/Dockerfile` — same audit.
7. Verify `deployment/Caddyfile` has no hard-coded `call-bot/` path (Caddyfile is usually just routes, but check).

##### 2. unitalk_recorder removal

8. Delete directory `unitalk_recorder/` (7 files: `recorder.py`, `transcriber.py`, `analyze.py`, `config.py`, `install.sh`, `call-recorder.service`, `requirements.txt`).
9. Delete `call_bot/api/routes/call_events.py` (SSE endpoint + `publish_call_event` — was the recorder feed).
10. Delete `call_bot/api/routes/call_new.py` (CALL_NEW / CALL_START webhook handler — its sole purpose was publishing to recorder SSE; no business value without the recorder).
11. **Remove `publish_call_event()` calls from still-needed webhook handlers** (recorder is gone but these handlers do real work and stay):
    - `call_bot/api/routes/call_end.py:13` — delete `from call_bot.api.routes.call_events import publish_call_event` import + the `await publish_call_event(...)` call at line ~173. The rest of `handle_call_end` (disposition, mark_called, card render) stays.
    - `call_bot/api/routes/call_answer.py:13` — same treatment: delete import + `await publish_call_event(...)` at line ~63. Keep `answered=True` + card re-render logic.
12. Update `call_bot/api/routes/__init__.py` — remove the `CALL_NEW` dispatch branch (line 67-68: `if payload.event == "CALL_NEW": return await handle_call_new(...)`). Also remove `from call_bot.api.routes.call_new import handle_call_new` import (line 13). Log-only events (`CALL_TRANSFER`) stay in their existing logging branch; CALL_NEW / CALL_START fall through to the same log-only branch.
13. Update `main.py` — remove `from call_bot.api.routes.call_events import router as call_events_router` import (line 24) + `app.include_router(call_events_router)` call (line 204).
14. Delete recorder/SSE tests (grep-confirmed to exist):
    - `tests/call_bot/api/test_call_events.py` — SSE endpoint + auth tests.
    - `tests/call_bot/api/test_call_event_publish.py` — `publish_call_event` Redis pub/sub tests.
    - `tests/call_bot/api/test_call_new.py` if it exists.
    - **Update** (do NOT delete) `tests/call_bot/api/test_call_end.py` + `tests/call_bot/api/test_call_answer.py` — remove assertions that check `publish_call_event` was called; keep the core webhook behaviour tests.
15. `.claude/rules/unitalk-api.md` — delete CALL_NEW + CALL_START rows from the "Webhook events" table; add note that CALL_TRANSFER + stray events are logging-only.
16. `.claude/rules/dev-setup.md` — delete the "Audio recorder (unitalk_recorder/)" section entirely.
17. `.claude/rules/project-structure.md` — delete the `unitalk_recorder/` sub-tree + `call_events.py` + `call_new.py` entries from the `call_bot/api/routes/` listing.
18. Settings cleanup — `libs/config.py`:
    - `CallBotConfig.sse_secret: str = ""` (line 37) — **delete**. It's inside `CallBotConfig`, not global `Settings`, but still lives in `libs/config.py`.
    - `.env`, `.env.test`, `.env.example` — remove `CALL__SSE_SECRET=...` lines.
    - Verify no other recorder-only fields: `grep -rn "sse_secret\|SSE_SECRET\|recording_dir\|RECORDER_" libs/ call_bot/ --include="*.py"` must return empty after edits.

##### 3. visa_bot removal

18. Delete directories:
    - `visa_bot/` (entire package — 3835 lines of code per `wc -l`)
    - `tests/visa_bot/` (entire test tree)
    - `supabase/` — entire top-level directory (Supabase CLI config + 26 SQL migration files, all for visa_bot). Contains `config.toml` + `migrations/2026*_*.sql`. call_bot uses its own `db/migrations/call_bot/` runner — unrelated to Supabase CLI.
    - Any `db/migrations/visa_bot/` if it exists (visa_bot used Supabase CLI exclusively, so likely none).
19. Update `main.py`:
    - Delete imports at lines 42-43 (`from visa_bot.features import auto_discover as discover_visa_features` + `from visa_bot.providers import get_all_providers as get_visa_providers`).
    - Delete `discover_visa_features(container)` from the lifespan auto-discover loop (post Phase S4b the loop will iterate call_bot + potential + visa — just remove visa).
    - Delete `get_visa_providers()` splat from `make_async_container(...)` arguments.
20. Update `tests/conftest.py` — delete `supabase` fixture + any visa-specific helpers.

##### 4. libs/ dead code removal (unlocked by visa_bot deletion + S4c)

21. Delete directories:
    - `libs/ocr/` — ALL 6 files (`errors.py` with `OcrApiError` + `OcrExtractionError`, `textract_service.py` with AWS Textract client, `gemini_service.py` with Gemini SDK wrapper, `ocr_pipeline.py` with Pillow image preprocessing, `templates.py` with `OcrTemplates`, `__init__.py`).
    - `tests/libs/ocr/` (test_textract_service.py, test_gemini_service.py, test_ocr_pipeline.py).
22. Delete files:
    - `libs/providers/ocr.py::OcrInfraProvider` (provided TextractService, GeminiService, OcrPipeline — all deleted).
    - `libs/common/provide_menu.py` + `tests/libs/common/test_provide_menu.py` + `tests/libs/common/test_provide_menu_resilience.py`.
    - `libs/common/clear_handler.py` + `tests/libs/common/test_clear_handler.py`.
    - `libs/middleware/feature/topic_access.py` + `tests/call_bot/features/topic/test_topic_access.py` (already deleted by S4c — verify).
    - `tests/libs/middleware/test_topic_access*` if exists.
22a. **Update `tests/libs/test_errors.py`** — grep-confirmed has 3 OCR refs: line 16 (`from libs.ocr.errors import OcrApiError, OcrExtractionError`), line 56 (`assert issubclass(OcrExtractionError, UserError)`), line 73 (`assert issubclass(OcrApiError, InfraError)`). Remove the import + both OCR-specific assertions. File still has value (tests for `BaseAppError` / `UserError` / `InfraError` hierarchy in `libs/errors.py`) — keep the file, strip the OCR-only test methods.
23. Update `libs/providers/__init__.py::get_libs_providers()` — remove `OcrInfraProvider` from returned list. Now returns only `[InfraProvider]`.
24. Update `libs/providers/infra.py::InfraProvider`:
    - Delete `get_supabase(settings)` provider method (yield-based).
    - Delete `from supabase import AsyncClient, acreate_client` import.
    - `AsyncClient` no longer provided from DI — any remaining consumer will fail to resolve (grep confirms zero call_bot/potential consumers).
25. Update `libs/config.py::Settings`:
    - Delete `supabase_url` + `supabase_key` fields (only visa_bot repos consumed them).
    - Delete `aws_textract_access_key_id` + `aws_textract_secret_access_key` + `aws_textract_region_name` fields (lines 82-84) — only `TextractService` consumed them and it's deleted in §21.
    - **KEEP** `gemini_api_key` — still consumed by `potential/providers/llm_normalizer.py::LLMNormalizerProvider` (line 24). Verified: after `libs/providers/ocr.py` deletion the only remaining consumer is the potential LLM normalizer.
    - `.env.example` lines 30-33: keep `GEMINI_API_KEY=...`, remove `AWS_TEXTRACT_ACCESS_KEY_ID`, `AWS_TEXTRACT_SECRET_ACCESS_KEY`, `AWS_TEXTRACT_REGION_NAME`.
    - `.env`, `.env.test` — same cleanup for `AWS_TEXTRACT_*` env vars.
26. Update `libs/middleware/__init__.py` — remove `TopicAccessMiddleware` re-export.
27. Update `pyproject.toml`:
    - **Remove from `[project.dependencies]`:** `"supabase>=2.28.0"` (visa only), `"boto3>=1.35.0"` (Textract only), `"Pillow>=11.0.0"` (OCR pipeline only), `"boto3-stubs~=1.42.63"` (after boto3 gone), `"email-validator>=2.0.0"` (only `get_email.py` owner handler used it — gone in sub-phase A).
    - **Remove from `[dependency-groups].dev`:** `"types-boto3>=1.35.0"` (orphan after boto3 removal), `"aiogram-dialog>=2.5.0"` (only consumers in 2 deleted test files per sub-phase A).
    - **Remove from `filterwarnings`:** `"ignore::DeprecationWarning:supabase"`.
    - **KEEP:** `aiogram`, `aiogram-calendar` (libs/flows/date_picker.py), `dishka`, `httpx`, `pydantic`, `phonenumbers` (contact_form_service + import_service — WAIT: import_service deleted in A, so phonenumbers stays only if contact_form_service still uses it — verify grep), `pydantic-settings`, `redis`, `stamina`, `structlog`, `cachetools`, `google-genai` (GeminiLLMNormalizer), `fastapi`, `uvicorn`, `uvloop`, `asyncpg`.
    - **Final grep audit after deletion (MUST return empty):** `grep -rn "import boto3\|from PIL\|from botocore\|import supabase\|from supabase\|from aiogram_dialog\|import email_validator\|from email_validator" libs/ call_bot/ potential/ tests/ main.py --include="*.py"`.
28. Update `tests/conftest.py` — grep for `supabase` / `SUPABASE_` env references; remove. The `_with_clean_db` fixture used by repo tests stays (asyncpg-based), supabase one deletes.
29. Update `.env.example` / `.env.test` — remove `SUPABASE_*`, `AWS_*` (if Textract only), any visa/recorder-only vars.

##### 5. Specs + rules cleanup

30. `.claude/rules/project-structure.md` — huge edit:
    - Delete entire `visa_bot/` sub-tree.
    - Delete entire `unitalk_recorder/` sub-tree.
    - Delete entire `libs/ocr/` sub-tree.
    - Delete `libs/providers/ocr.py` entry.
    - Delete `libs/common/provide_menu.py` + `clear_handler.py`.
    - Delete `libs/middleware/feature/topic_access.py`.
    - Delete `call_bot/api/routes/call_events.py` + `call_new.py` + `webhook_utils.py` if orphan.
    - Delete `tests/visa_bot/`, `tests/libs/ocr/`, `tests/libs/common/test_provide_menu*` + `test_clear_handler`.
    - Update `deployment/` paths (no more `call-bot/` nesting).
31. `.claude/rules/topic-handlers.md` — delete file entirely (no remaining supergroup-topic feature).
32. `.claude/rules/middleware.md §19` — remove the "Supergroup forum topic (call_bot/topic, visa_bot/topic)" row from the surface table; only "Private DM, no topics" + "Private DM with topics" rows remain. Drop any mention of `TopicAccessMiddleware`.
33. `.claude/rules/dependency-injection.md` — remove rules mentioning OcrInfraProvider, VisaOcrProvider, AddGirlProvider, GirlProvider, visa_bot providers, Supabase AsyncClient in InfraProvider. Keep potential + call_bot rules.
34. `.claude/rules/architecture.md` — remove visa_bot-specific rules if any (should be none — architecture.md is generic, verify).
35. `.claude/rules/database.md` — remove `## visa_bot — Supabase` sections; section #14 (Supabase CLI migrations) deletes entirely. Keep only call_bot asyncpg + migration runner rules.
36. `.claude/rules/handlers.md` — remove any rule citing visa_bot handlers or topic-handlers-md rules #10 etc.
37. `.claude/rules/security.md` — audit for Supabase-specific guidance; keep generic rules (SQL param, secrets in .env).
38. `.claude/rules/testing.md` — remove visa_bot test scope rule; update "call_bot work" section to the only scope.
39. `.claude/rules/main.md` — Webhook API routes section: remove `CALL_NEW`, `CALL_ANSWER` (stays), `call_events.py`, `call_new.py` rows. Keep `call_end.py` + `call_answer.py` + `webhook_utils.py`.
40. `.claude/rules/development-plan.md` — delete the entire `### visa_bot` phases section (V4b–V14). Keep the call_bot + potential phase sections.
41. `CLAUDE.md`:
    - Update "Test execution" section: `pytest tests/call_bot/ tests/libs/ tests/potential/` becomes the only scope; remove "visa_bot work" line.
    - Remove `tests/visa_bot/` reference.
    - Remove `supabase` mentions.
42. `docs/visa/` — **KEEP AS-IS**. These are specs for the future rewrite. Add a one-line banner at the top of `docs/visa/architecture.md`: `**Status:** rewrite from scratch planned. Current codebase contains no visa_bot implementation.`
43. `docs/call/` — verify no file references visa_bot by name or cross-imports.
44. `PROGRESS.md` — add Phase S4c entry summarizing all sub-phases A..G.

##### 6. Post-deletion validation

45. Run `pytest tests/call_bot/ tests/libs/ tests/potential/` — expect substantial test count drop (visa_bot = 3835 LoC of implementation + some ratio of tests; OCR tests + provide_menu tests + clear_handler tests removed too).
46. Run `mypy --ignore-missing-imports main.py libs/ call_bot/ potential/` — no unresolved imports from deleted modules.
47. Run `ruff check` + `ruff format` across the whole repo — deleted imports should surface as unused.
48. Smoke-check: `docker compose -f deployment/compose.yaml config` validates the new deployment path.

**Constraints — MUST NOT break:**
- call_bot trainee runtime behaviour — `/start`, contact call, disposition, webapp form.
- potential pipeline runtime behaviour (post S4b).
- `setup_bot_info` + `setup_telegram_error_handler`.
- `asyncpg.Pool` (local Postgres for call_bot + potential) — stays.
- `RedisStorage` — stays.
- `libs/flows/*` — stays (consumed by potential).
- `libs/i18n.py`, `libs/telegram/*` (edit_message, filters, topics, colored_button, protocols) — stays.
- `GeminiLLMNormalizer` + `google-genai` dep — stays (potential S3 LLM).
- `docs/visa/` specs — stay as documentation for future rewrite.

**Task breakdown (plan writer expands into TDD steps):**
1. Fresh grep audit: re-verify every cross-reference in "Verified scope" list against current code; list exact line numbers. If any consumer appeared since planning time — add to appropriate sub-phase.
2. **Sub-phase A — call_bot owner UI** (FIRST): delete `call_bot/features/topic/`, passport OCR files, ImportService files, owner scenario tests, grep-gated manager protocols/repo methods + Settings topic fields. After A: run `pytest tests/call_bot/` — expect drops but zero failures from deleted imports.
3. **Sub-phase B — deployment flatten**: move `deployment/call-bot/*` → `deployment/*`, update `.github/workflows/deploy.yml` (3 path changes), smoke `docker compose config`.
4. **Sub-phase C — unitalk_recorder**: delete directory + orphan endpoints (`call_events.py`, `call_new.py`) + strip `publish_call_event` calls from call_end/call_answer + webhook dispatch update + tests + docs/rules.
5. **Sub-phase D — visa_bot**: delete `visa_bot/` + `tests/visa_bot/` + main.py imports + providers splat + `tests/conftest.py::supabase` fixture.
6. **Sub-phase E — libs/ dead code** (unlocked by A + C + D): delete `libs/ocr/`, `libs/providers/ocr.py`, `libs/common/provide_menu.py`, `libs/common/clear_handler.py`, `libs/middleware/feature/topic_access.py` + their tests + `tests/libs/test_errors.py` OCR refs cleanup.
7. **Sub-phase F — config/deps**: `Settings` fields (supabase_url/key, aws_textract_*, sse_secret, optional topic_group_id/topic_id), `pyproject.toml` deps (supabase, boto3, Pillow, boto3-stubs, types-boto3, email-validator, aiogram-dialog + filterwarnings entry), `.env.example` / `.env` / `.env.test` env vars. Keep `gemini_api_key`.
8. **Sub-phase G — rules + specs**: single pass through all `.claude/rules/*.md` removing references (project-structure.md, middleware.md §19 row, topic-handlers.md whole file, handlers.md owner rules, architecture.md visa refs, database.md Supabase section, dependency-injection.md OCR/visa providers, main.md webhook routes, testing.md visa scope, development-plan.md visa_bot phases); `CLAUDE.md` test-scope update; `docs/visa/architecture.md` status banner; audit `docs/call/` for visa refs.
9. Full validation: `pytest tests/call_bot/ tests/libs/ tests/potential/`, `mypy --ignore-missing-imports main.py libs/ call_bot/ potential/`, `ruff check` + `ruff format`, `docker compose -f deployment/compose.yaml config`.
10. `PROGRESS.md` entry covering all 4 cleanups.
11. Run full post-work sequence (/lint → /test-quality → /audit → /pr-review-toolkit:review-pr → /commit → /progress).

**Phase ordering note:** Within S4c, sub-phases MUST run in order A → B → C → D → E → F → G — especially:
- Sub-phase A must be first: it removes `call_bot/features/topic/` which is the last call_bot consumer of `libs/common/provide_menu` + `clear_handler` + `TopicAccessMiddleware`. Without A done, the sub-phase E deletion of those libs modules breaks the build.
- Sub-phase E must be AFTER A + C + D: `libs/ocr/*` has visa_bot (D) + call_bot owner (A) consumers; `provide_menu` / `clear_handler` / `TopicAccessMiddleware` have visa_bot (D) consumers.
- Sub-phases B + C can technically swap but keep numerical order for readability.

Overall execution order across phases: **S4b → S4c → S5**.

---

#### Phase S5: Track B — analyses + treatment + retake
**Context:** Second track with doctor verdicts (ok / treatment / rejected). Treatment cycle (text input + end date) + retake uses same flows recursively. Режим 3 "Не подходит" on main card after doctor rejection.
**Bilingual UI (MANDATORY):** sub-card titles (analyses/treatment), doctor-verdict buttons (`[✅ Всё ок]`, `[🤒 Лечение]`, `[🔴 Не подходит]`), Режим 3 card banner + reason display, "пересдача"/"продлить"/"не лечилась" texts, all HintTables — all via `_t(ru, uz)`.
1. **`compute_track_b` — full** — all states per `main-card.md` (empty, appointed, overdue_not_arrived, submitted, overdue_no_result, treating, treating_overdue, retake_appointed, retake_overdue, retake_submitted, retake_overdue_no_result, closed_success, closed_negative, rejected).
2. **Handlers analyses assignment** — `[🧪 Анализы]` → DatePickerFlow → `action_scheduled(kind=analysis)`. `[📅 Перенести]` → `action_extended`.
3. **Handler `[✅ Пришла]`** — `analysis_submitted` event.
4. **Handler `[❌ Не пришла]`** — TextInputWithLLMFlow → `action_cancelled(no_show)` with bilingual.
5. **Handlers doctor verdict** — `[✅ Всё ок]` / `[🤒 Лечение]` / `[🔴 Не подходит]`.
   - OK → `analysis_result(verdict=ok)` → cycle closes
   - Treatment → TextInputWithLLMFlow (description) + DatePickerFlow (end_date) → `analysis_result(verdict=treatment_needed)` + `action_scheduled(kind=treatment)`
   - Rejected → TextInputWithLLMFlow (doctor reason) → `contact_rejected` + `UPDATE contacts.rejected_at` (multi-event transaction).
6. **Treatment sub-card** — buttons `[🧪 Пересдача]` / `[📅 Продлить]` / `[❌ Не лечилась]`.
   - Пересдача → DatePickerFlow → `action_scheduled(kind=analysis, is_retake=True, previous_treatment_event_id)`
   - Продлить → TextInputWithLLMFlow (added_description) + DatePickerFlow → `action_extended` with bilingual
   - Не лечилась → TextInputWithLLMFlow → `action_cancelled(not_treated)`.
7. **Main card Режим 3** — after `contact_rejected`: display `🧪🔴 Не подходит по анализам` + reason + `[🗑 В архив]` / `[◀ К списку]` / `[✏️]` / `[📜]` buttons only.
8. **Sub-cards** (`render/sub_analyses.py`, `render/sub_treatment.py`) with HintTables.
9. **Tests** — scenarios "назначила → сдала → всё ок" + "...→ treatment → пересдача → ok" + "→ rejected → Режим 3" + "не пришла с причиной" + "продлить лечение".
10. **Update specs and rules (MANDATORY)**
   - **docs/potential/analyses-flow.md**: verify ALL cards + all flows + verdict logic match.
   - **docs/potential/main-card.md**: verify Track B states table + Режим 3 rendering.
   - **docs/potential/db-schema.md**: verify `action_scheduled(analysis|treatment)`, `action_extended`, `action_cancelled(no_show|not_treated)`, `analysis_submitted`, `analysis_result(ok|treatment_needed|rejected)`, `contact_rejected`.
   - **docs/potential/architecture.md**: mark S5 DONE in §17.
   - **.claude/rules/project-structure.md**: add Track B handlers + templates.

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

### visa_bot
Completed: V1–V4a. See `docs/plans/` + `PROGRESS.md`.
#### V4b: Girl duplicates
Level 1 (same passport), level 2 (name+DOB, new passport). Pause flow, blacklist, restore from blacklist. Spec: `girls/add-girl.md`.
#### V5: Girl list
Load all active, calculate days, sort by urgency. Filters (📋🇺🇦🇲🇩🇺🇿🤰⏸). Pagination (◀️ 2/3 ▶️). Spec: `girls/girl-list.md`.
#### V6a: Card — card_builder + UA
`card_builder.py`, render 9 Ukraine flows, pregnancy block, Moldova block. Spec: `girls/girl-card.md`, `girls/cards-ukraine.md`.
#### V6b: Card — MD + UZ + buttons + toggle
Render 2 Moldova flows, 2 Uzbekistan flows. Buttons by state. Toggle history (🔽/🔼). Navigation (◀️ Back). Spec: `girls/cards-moldova.md`, `girls/cards-uzbekistan.md`, `girls/buttons-keyboard.md`.
#### V7: Stamp photo upload
OCR stamps (Textract → Gemini, array results). Batch upload + [Done]. Passport number check. Passport change. All 10 flows (A–K). Spec: `actions/photo-stamps.md`.
#### V8: Manual date entry
Smart buttons by state (UA: exit/extension/expulsion/residence, MD: exit, UZ: exit). Rebuild after each input. Date validation. Spec: `actions/manual-dates.md`.
#### V9: Pregnancy — input/update/miscarriage
Input days, update term, miscarriage + confirmation. 🤰 block in card (5 states). Passport alerts. Spec: `actions/pregnancy.md`.
#### V10: Pregnancy — Birth
7-step flow (date, cesarean, phones, can_return). phonenumbers validation. post_birth_records + post_birth_phones. Block 📥/✏️ until filled. UA only. Spec: `actions/pregnancy.md`, `system/post-birth.md`.
#### V11: Completion + pause
🏁 Complete: buttons by state (UZ+born → 🏁+🖤, others → 🖤+🔄). Pause card (UA/MD with 📥✏️, UZ with 🔓). Restore. Spec: `actions/archive.md`.
#### V12: Calculate by date
🇲🇩/🇺🇦 buttons in card. Date input, recalculate. Independent dates in UZ. FSM data, reset on close. Spec: `actions/calc-date.md`.
#### V13: Alerts
Scheduler (APScheduler or asyncio). AlertService — 5 alert types. Daily digest in general topic. Redis dedup. Spec: `system/alerts.md`.
#### V14: Integration + deploy
main.py — discover visa features. Config (visa_bot topic_thread_id). E2E tests. Deploy.
