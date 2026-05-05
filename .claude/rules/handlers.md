# Handlers
Before writing handlers, read the skill:
- `~/.claude/skills/python-layered-architecture/SKILL.md` and relevant `references/`
For middleware patterns: see `middleware.md` and `~/.claude/skills/python-layered-architecture/references/middleware-patterns.md`
## Feature lifecycle
Features register `@router.startup()` / `@router.shutdown()` in `setup()` for init/cleanup.
## CRITICAL
1. **Handlers are thin** — parse input → call service → send response; zero business logic. If handler has 5+ steps of orchestration (get data → call API → handle error → write state → render) — extract a service. Handler should be: parse → call → render
2. **Max 5 DI deps per handler** — if a handler needs 6+ `FromDishka[...]` parameters, it has too many responsibilities. Extract a service that encapsulates the logic and inject that service instead. Examples: `on_call`: 2 deps (ContactCaller, CardDataFetcher); `on_refresh`: 2 deps (CallHistoryRefresher, CardDataFetcher); `on_disposition`: 3 deps (DispositionApplier, CardDataFetcher, Settings)
3. **No Telegram types in services** — pass primitives (`int`, `str`, `list[int]`), never `Message` / `CallbackQuery` / `User`
4. **Trainee: callback handlers + render** — `TraineeAction(CallbackData)` for all trainee actions. `render_card()` / `render_batch_list()` → `_edit_message()`. No aiogram-dialog. Primary phone from `data.phones` via `primary_phone()` helper
5. **Descriptive DI parameter names** — `trainee_session` not `session`, `contact_caller` not `caller`, `history_refresher` not `refresher`. Name must tell what the dependency IS and WHERE it comes from without reading the type annotation
## HIGH
6. **Feature auto-discovery** — `auto_discover()` in `features/__init__.py` scans subpackages for `setup() -> Router`. Each feature is self-contained. `PRIORITY` dict controls ordering. No manual registration in main.py
7. **FSM storage = Redis** — `RedisStorage.from_url(settings.redis_url)` in `create_dp()`. State persists across restarts. Topic handlers use FSM for multi-step flows
8. **FSMStrategy.USER_IN_TOPIC** — set on Dispatcher for forum topic FSM isolation. Key = `(chat_id, user_id, thread_id)` — prevents cross-topic interference
9. **Sub-routers per flow** — feature with multiple flows creates `handlers/` with separate Router per flow. Common middleware on feature router (inherited by sub-routers). Flow-specific middleware/filters on sub-router. `handlers/__init__.py` contains `register_all(router)` which includes all sub-routers
10. **Sub-router order matters** — `include_router()` order = handler priority. Command handlers (e.g. /start) BEFORE content filter sub-router, otherwise filter blocks commands
11. **`@inject` on handlers** — Dishka `@inject` decorator goes AFTER `@router.message(...)` or `@router.callback_query(...)`. Handler receives `FromDishka[Service]` in signature
12. **Callback answer pattern** — `CallbackAnswerMiddleware(pre=True)` auto-answers all callbacks. Handlers WITHOUT dynamic text: no `callback.answer()` needed. Handlers WITH dynamic text: `@flags.callback_answer(pre=False)` between `@router` and `@inject` + `callback_answer: CallbackAnswer` parameter, set `.text` for dynamic responses. Decorator order CRITICAL: `@router` → `@flags` → `@inject` → `async def`
13. **Background render** — `fire_and_forget_render()` / `fire_and_forget_batch_render()` for edit_message handlers (on_contact, on_call, on_refresh, on_disposition, on_back). NOT for send_message handlers that need msg_id back (on_understood). `_pending_renders` set prevents GC + `add_done_callback` logs errors
## MEDIUM
10. **Error handling: expected vs unexpected** — expected business errors (`ImportValidationError`) catch in the handler → reply to user. Unexpected errors propagate to `TelegramErrorMiddleware`. In trainee handlers — catch `ContactNotFoundError`, show alert via `callback.answer()`
11. **CallbackData pattern** — `TraineeAction(CallbackData, prefix="trainee")` with `action: str` and optional `contact_id: int | None`. Topic uses `TopicMenuCallback` + `ManagerActionCallback`. **Prefix uniqueness inventory (PM-S5c-6 — extend when adding a new CallbackData):** `trainee`, `disposition`, `c` (PotCard), `lp` (PotListPage), `lo` (PotListOpen), `f` (PotFlow), `psub`, `trkb`, `trkc` (S6 Phase 4 — Track C "Другое" sub-card), `fin`, `tab` (S5c inline-tab switch), `flt` (PotFilterPick — S7), `flm` (PotFilterMeta — S7), `r` (PotRefresh — S11; single character to save the 64-byte budget). S14 Task 8.3 dropped `tpc` (TreatmentProlongChoice — S13 sub-scope C); `[📅 Продлить]` is now always a compound LLM+DatePicker flow per Rule 12.
12. **FSMMessageTracker** — bulk tracking (track/send_and_track/clear_all) + named tracking (track_named/get_named/delete_named). Used in topic handlers. Trainee uses `RedisTraineeSession.save_msg_id()` instead
13. **Webhook handler** — FastAPI `call_bot/api/routes/unitalk.py` with `DishkaRoute` + `FromDishka[Type]`. `_verify_secret` via `Depends()`, `CallEndPayload` as body param → `call_state.set_result()` → `call_marker.mark_called()` (skip NOMONEY) → `render_card()` → 200. Separate uvicorn process. Reads `lang` from `data.call_state.lang` (saved when trainee clicked "Call")
14. **Assert type narrowing** — `assert isinstance(event, Message)`, `assert callback.bot is not None` in handlers for aiogram dynamic types
15. **Edit-only message updates** — `_edit_message()` in `render_card.py` tries `edit_message_text()`, catches `TelegramBadRequest`/`TelegramNotFound`/`TelegramForbiddenError`, logs and returns. No fallback `send_message`. `TelegramNetworkError` intentionally NOT caught (transient — propagates to fire-and-forget callback). If msg_id becomes stale (user deleted message, bot blocked) — recovery is via `/start`. Render chain no longer takes `RedisTraineeSession` parameter
16. **Three messages on /start (always full onboarding)** — /start ALWAYS sends all 3 onboarding steps (contacts, calling, disposition) regardless of returning trainee. No "Готовы продолжить?" shortcut. Message 3 ("Understood" button) → edited to batch. `msg_id` in Redis = message 3 ID. Messages 1–2 stay in chat permanently
17. **/start preserves batch** — `reconcile()` marks called + keeps assigned contacts (no release). `reset_keep_cursor()` clears batch/msg_id/onboarding. Call states NOT reset — preserved for batch resume. Old bot messages deleted via `delete_messages()` before reset. If no free contacts after onboarding — shows "Свободных контактов нет" + 🔄 Обновить button; clicking refresh retries load_batch
18. **Batch handlers use load_batch** — `on_understood`/`on_new_batch`/`on_refresh_batch` call `BatchService.load_batch(telegram_id)` which orchestrates: calc_start_position or resume_batch → get_batch → save to Redis. Handler receives `list[int] | None` (None = BatchExhaustedError → show empty state). `BatchService` has 6 deps (reader, call_marker, releaser, fetcher, call_state, role_reader)
19. **Card on_call marks WRONG_PHONE** — `on_call` calls `call_marker.mark_called(contact_id, "WRONG_PHONE")` before rendering error card
20. **Card on_refresh marks called** — when refresh finds a final result, calls `call_marker.mark_called(contact_id, state)` before re-rendering
21. **Disposition — no external sync** — `on_disposition` handler does fetch → `apply_disposition()` → patch contact → `fire_and_forget_render()`. The "Потенциальные" workflow lives in `potential/` package with its own topic.
22. **Call button after disposition** — `_CALL_AFTER_DISPOSITIONS` frozenset in `render_card.py`. After disposition selected, 📞 shown for: `not_talked`, `no_audio`, `no_answer`, `busy`. Hidden for remaining 9 dispositions
23. **✏️ Edit button (Mini App)** — `InlineKeyboardButton(web_app=WebAppInfo(url=...))` appears when `call_state.answered=True`. URL from `settings.call.webapp_url`. Hidden during disposition potential. PUT `/form/{id}` triggers card re-render after save (best-effort)
24. **CALL_ANSWER webhook** — `call_answer.py:handle_call_answer()`. Parses meta, sets `answered=True` in RedisCallState, re-renders card with ✏️ button. Same DI deps as CALL_END minus `call_marker`
25. **POST /api/webapp/error** — frontend error reporting. Accepts `ErrorReportRequest(message, stack?, url?, contact_id?)`. Auth via `get_telegram_user` (same as form). Rate limit: 10 errors/min per user via in-memory `TTLCache[int, int](maxsize=10_000, ttl=60)`. Logs `logger.error("webapp_error", ...)` → TelegramErrorHandler auto-forwards to error topic. No service layer — endpoint logs directly
26. **POST /api/webapp/contact** — create new contact. Auth via `get_telegram_user`. `ContactCreateRequest` body (name required, 1-5 phones). Creates contact with `status=assigned`, `disposition=manually_added`. Returns `{ contact_id }`. Phase S5b: the endpoint no longer triggers topic-ensure side-effect; the `potential/` tab surfaces the contact via its own event-fold read path.
27. **➕ Добавить анкету (batch keyboard)** — `WebAppInfo` button at bottom of `build_batch_keyboard()`. Opens Mini App with `?mode=create`. Shown when `webapp_url` is configured. Bilingual: RU "➕ Добавить анкету", UZ "➕ Anketa qo'shish". All batch handlers inject `Settings` and pass `settings.call.webapp_url`
## Trainee /start (call_bot, Phase S5c)
28. **/start drains legacy + batch-deletes prior cycle + installs main.** `call_bot/features/trainee/handlers/start.py` injects `RedisTraineeSession + RedisCallState + BatchFetcher + MainMessageService + Settings` = 5 DI deps. Flow: (1) `drain_legacy_keyboard_anchor(tid)` (one-shot S5b → S5c migration of the renamed Redis field) → (2) `get_cleanup_msg_ids` → `bot.delete_messages` in chunks of 100 (Bot API ≤100 ids) → `clear_cleanup_msg_ids`, suppressing `TelegramBadRequest`/`TelegramNotFound`; `TelegramForbiddenError` propagates per PM-S5c-5 → (3) if a legacy anchor was found, delete its message + send `ReplyKeyboardRemove` wipe + track wipe id (PM-S5c-3) → (4) `batch_service.reconcile(tid)` → `clear_batch` → `save_current_contact_id(None)` → (5) `load_batch(tid, last_id)`; on `BatchExhaustedError` render empty placeholder (🔄 Обновить). Success: `format_batch_text` + `build_batch_keyboard` → `main_msg.install_main(content_text, content_kb)` which sends anchor + main, saves both ids in Redis, AND tracks both in `cleanup_msg_ids` for the next /start.
29. **Tab-switch callback handler.** `call_bot/features/trainee/handlers/tab_switch_callback.py` registers ONE `@router.callback_query(TabSwitch.filter())` handler that delegates to `TabRenderCoordinator.switch_tab(tid, target=callback_data.to)`. Decorator order per §12: `@router → @flags.callback_answer(pre=False) → @inject → async def`. Single DI dep: `coordinator: FromDishka[TabRenderCoordinator]`. On already-active tap, sets `callback_answer.text = result.popup_text` for the toast. Module-level `handle_tab_switch` extracted for direct test invocation (no Dishka container needed). Single inline-tab handler covers BOTH targets (obzvon + potential).
30. **Card handlers track `current_contact_id`.** `on_contact` saves `current_contact_id` after a successful card fetch; `on_back` clears it (None). Webhook uses this field via `WebhookCardRenderer.render_if_active` to decide whether to render.

## Potential pipeline handlers (Phase S5c)
31. **No tab-switch text handler in `potential/`.** S5c removed `tab_switch_to_potential.py` — the inline-tab callback fires on the trainee router, and `TabRenderCoordinator` reads `RedisPotentialSession.get_ui_state` + calls `ListPageFetcher.fetch_page` itself before delegating to `MainMessageService.render_main(active_tab="potential", ...)`. The potential router exposes only the list/card/track sub-routers.
32. **List + card handlers.** `PotListPage` / `PotListOpen` / `PotCard` / `PotFilter` + `CardSG.viewing` FSM state. `contact_id` stored in FSM `state.data` on `PotListOpen`, read by every `PotCard` handler. `BACK_TO_LIST` restores saved `page`/`filter` from `RedisPotentialSession.get_ui_state()` and reads main_msg_id from `RedisTraineeSession` (S5b — main_msg_id lives on trainee session). Handler DI caps: `on_page`=3 (session, trainee_session, list_fetcher), `on_open`=4 (session, trainee_session, card_fetcher, state), `on_card_action`=4 (session, trainee_session, list_fetcher, card_fetcher). `on_open` unwraps TaskGroup `ExceptionGroup` via `except* ContactNotFoundError` + flag variable (cannot `return` inside `except*`). Handler logic extracted to module-level `handle_pot_list_page/open/card_action/filter_stub` so unit tests can call them with AsyncMocks.
34. **Track-action dispatcher pattern.** `PotCard.PERIOD` and `PotCard.ANALYSES` clicks delegate INSIDE `handle_pot_card_action` (aiogram "first match wins": a sibling router on `PotCard.filter(F.action == ...)` never fires because the broader filter consumes the event first). Each delegated handler (`handle_period_entry`, `handle_analyses_entry`) dispatches by track-state kind: EMPTY/CLOSED_* → enter picker (DatePicker for new cycle), active states → render sub-card. Sub-card buttons use a per-track `*Sub` CallbackData class (e.g. `PeriodSub` prefix `psub`, `TrackBSub` prefix `trkb`). Service classes (`PeriodService`, `AnalysisService`) orchestrate all writes; handlers never call `CandidateEventsRepository.append` directly.
35. **Mode-guard popups for cached pre-final keyboards.** `handle_pot_card_action` checks `card.mode` BEFORE dispatching PERIOD/ANALYSES/OTHER/FINAL clicks. If `mode in {REJECTED, IN_PROGRAM, NOT_JOINED}`, returns immediately with `callback_answer.text = MainCardTemplates.popup_<mode>(...)`. Single `card_fetcher.fetch_card` per click — guard fetch is the only one. `_TRACK_ACTIONS` frozenset gates which actions trigger the guard.
36. **Flow-cancel preserves FSM data.** Every consumer-registered CANCEL handler uses `await state.set_state(None)` instead of `state.clear()`. This preserves FSM data (including `contact_id`) so the handler can re-render a sub-card that reads `contact_id` from `data.get("contact_id", 0)`. SAVE handlers call `state.clear()` BEFORE business logic (idempotent retries).
36a. **Flow-cancel MUST carry `StateFilter` (folded from former Phase S16, 2026-05-04).** Every flow CANCEL handler `@parent.callback_query(FlowStepCb.filter(F.step == FlowStepAction.CANCEL))` MUST add `StateFilter(<flow_SG.state>)` adjacent to the FlowStepCb filter. Without it, aiogram's "first match wins" routing fires the WRONG handler when multiple flows share the same callback prefix — manifests as `AssertionError: state.expected is not None` in production logs because the routed handler renders a sub-card whose track-state precondition isn't met. For `PreconfirmTextInputFlow` consumers (archive_flow / return_flow), the `StateFilter` must include BOTH inner `waiting_input` AND any `step0_suggestions` state — CANCEL is reachable from both surfaces. Drift-lock test `tests/potential/features/potential_pipeline/handlers/test_cancel_handlers_have_state_filter.py` source-greps every flow file. NEW handlers added in S14/S15/S16/S17/S18 MUST satisfy this rule from first commit.
## libs/flows consumer contract
37. **`libs/flows/` FSM constructors register FSM transitions only; consumer owns SAVE/CANCEL via @inject.** Constructor (`create_text_input_llm_router`, `create_date_picker_router`, `create_preconfirm_router`) registers ONLY FSM transitions (entry → waiting_input / waiting_date → waiting_confirm / waiting_manual / waiting_manual_confirm). `on_save` / `on_selected` / `cancel_to` are NOT in the `*Config` dataclasses. `LLMNormalizer` is resolved via `@inject` + `FromDishka[LLMNormalizer]` INSIDE the `_on_input` handler of `libs/flows/text_input_llm.py` — constructor does not take `llm=` argument.

38. **Compound 2-stage flow pattern (text + date).** Used when a single trainee action needs both a text input and a date pick (e.g. "treatment description + end date"). Pattern: include `create_text_input_llm_router(text_cfg)` for stage 1 ONLY; do NOT include `create_date_picker_router`. Stage 1 SAVE handler stores normalized fields in FSM data via `state.update_data(...)` + `state.set_state(SG.waiting_end_date)` + manually emits a calendar via `build_calendar(lang).start_calendar()` + appends a CANCEL row + `edit_message`. Stage 1 SAVE writes ZERO DB events — partial-flow safety: trainee can abandon between stages with no orphan events. Stage 2 calendar handler (`StateFilter(SG.waiting_end_date) + SimpleCalendarCallback.filter()`) reads FSM data + calls the transactional service method. Stage 1 + stage 2 CANCEL handlers re-render the source sub-card via `state.set_state(None)`.

    Consumer pattern (call_bot-style, call_bot/trainee is the reference):
    ```python
    def create_period_cancel_router() -> Router:
        parent = Router(name="period_cancel")

        # FSM part from libs/flows -- transitions only
        fsm_config = TextInputLLMConfig(
            states=PeriodCancelSG, entry_filter=...,
            prompt_text=..., confirm_text=..., manual_prompt_text=..., llm_failed_text=...,
            btn_save_label=..., btn_edit_label=..., btn_cancel_label=...,
        )
        parent.include_router(create_text_input_llm_router(fsm_config))

        # SAVE — consumer's @inject handler on both confirm states
        @parent.callback_query(
            StateFilter(
                PeriodCancelSG.waiting_confirm,
                PeriodCancelSG.waiting_manual_confirm,
            ),
            FlowStepCb.filter(F.step == FlowStepAction.SAVE),
        )
        @inject
        async def on_save(
            cb: CallbackQuery,
            state: FSMContext,
            canceller: FromDishka[PeriodCanceller],
            card_fetcher: FromDishka[CardFetcher],
            bot: FromDishka[Bot],
        ) -> None:
            ctx = await build_save_context(cb, state)  # helper from libs/flows
            await state.clear()  # PM-S3-4 (before business logic, idempotent retries)
            # ... business: fetch card, find prev_id, call canceller, re-render ...

        # CANCEL — consumer's @inject handler
        @parent.callback_query(FlowStepCb.filter(F.step == FlowStepAction.CANCEL))
        @inject
        async def on_cancel(
            cb: CallbackQuery,
            state: FSMContext,
            card_fetcher: FromDishka[CardFetcher],
            bot: FromDishka[Bot],
        ) -> None:
            await state.set_state(None)  # PM-S4-3 preserves FSM data
            # ... re-render sub-card / main card ...

        return parent
    ```

    All `create_xxx_router()` factories take NO arguments (call_bot convention). Middleware + filters go in `setup()` on the parent router. `ManagerAccessMiddleware` attached ONCE on parent. **Phase S9: `ContentFilterMiddleware` is GLOBAL** — single instance attached to `dp.message.outer_middleware` in `main.py::create_dp`; sub-routers no longer carry per-router instances. Each feature's `register_all(parent, content_mw)` walks its `StatesGroup`s and calls `content_mw.register(state.state, rule)` for each `waiting_input` / `waiting_manual` state. See `.claude/rules/middleware.md §15` for the recipe and `tests/libs/middleware/test_content_filter_drift.py` for the drift-lock contract that fails CI when a new flow forgets to register.

38. **PotCard dispatch reads contact_id from session, not FSM (Phase S10).** Every `PotCard` action handler (in `handle_pot_card_action`), every track dispatcher (`handle_period_entry`, `handle_analyses_entry`, `handle_other_entry`), and both history handlers (`handle_pot_history_open`, `handle_pot_history_back`) MUST read `contact_id` from `RedisPotentialSession.get_ui_state(tid)["opened_contact_id"]`, never from `state.get_data()`. FSM is wiped by every compound-flow `state.clear()` (39 call sites); the session-backed field outlives those clears. Future PotCard actions added to `CardAction` require ZERO FSM reads.

    **Two-store split (do not collapse):**
    - **FSM `state.data["contact_id"]`** — per-flow scratch. Write in flow ENTRY handlers (`enter_period_picker`, `enter_analyses_picker`, `enter_other_flow`, `enter_archive_flow`, `enter_return_flow`). Read by date-picker SAVE / text-input LLM SAVE / picker-confirm handlers (the "flow internals"). Cleared by `state.clear()` at every flow's SAVE / CANCEL boundary.
    - **`RedisPotentialSession.opened_contact_id`** — per-card-view scratch. Write on `PotListOpen` and on filter ops that preserve the field. Cleared on `BACK_TO_LIST` and on `unlink` (deactivation cleanup). Read by the dispatch layer (`handle_pot_card_action`, all three track dispatchers, both history handlers).

    **Drift-lock test:** `tests/potential/features/potential_pipeline/handlers/test_card_no_fsm_read.py` source-greps the 5 dispatch files for `state.get_data()` and `*.get("contact_id")` / `*["contact_id"]`. **When adding a new dispatcher** (e.g. hypothetical `track_d/dispatcher.py`) you MUST add its path to the `_SCOPE` tuple in this test — auto-discovery would mask the maintenance signal. PR review enforces this.


39. **Phase S13 — Compound-flow nav + LLM error 3-category UX.** (1) Stage-2 SAVE in compound flows (`treatment_prolong` / `verdict_treatment` / `track_c entry`) renders the **main card**, not the source sub-card. CANCEL still renders the source sub-card (Track C entry CANCEL → main card per other-flow.md exception). (2) `[📅 Продлить]` is now a 2-button chooser (`TreatmentProlongChoice` callback, prefix `tpc`): `📅 Только дата` reuses latest treatment events `short_*`/`full_*` without LLM call; `📝 Уточнить` enters the existing compound flow. (3) LLM-failure surface is the SOURCE surface (sub-card or main card depending on flow) with a category-scoped banner appended (🔴 transient / 🚫 system / ⚠️ content via `format_llm_error_banner(category)`). No event written; trainee re-enters via the same flow. Per-flow source-surface mapping documented in `docs/plans/2026-05-01-phase-s13.md` Task 14. (4) **Unified text-input prompt** — every consumer flow uses `flow_prompt_text_input` from `libs.templates.flows` (returns `«Введите текст…»` / `«Matn kiriting…»`); per-flow `_prompt`/`_text_prompt` definitions are forbidden (drift-locked by `test_unified_prompt_drift.py`). (5) **Canonical payload keys** — Protocol parameters + service-write payloads use ONLY `short_ru/short_uz/full_ru/full_uz`; legacy `reason_*`/`description_*`/`doctor_note_*`/`doctor_reason_*`/`added_description_*` removed (DL-S13-1, DL-S13-2 drift-locks). FSM stash keys for compound flows also use `short_ru/uz` + `full_ru/uz` (was `description_ru/uz` + `description_full_ru/uz` in S12).
