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
11. **CallbackData pattern** — `TraineeAction(CallbackData, prefix="trainee")` with `action: str` and optional `contact_id: int | None`. Topic uses `TopicMenuCallback` + `ManagerActionCallback`
12. **FSMMessageTracker** — bulk tracking (track/send_and_track/clear_all) + named tracking (track_named/get_named/delete_named). Used in topic handlers. Trainee uses `RedisTraineeSession.save_msg_id()` instead
13. **Webhook handler** — FastAPI `call_bot/api/routes/unitalk.py` with `DishkaRoute` + `FromDishka[Type]`. `_verify_secret` via `Depends()`, `CallEndPayload` as body param → `call_state.set_result()` → `call_marker.mark_called()` (skip NOMONEY) → `render_card()` → 200. Separate uvicorn process. Reads `lang` from `data.call_state.lang` (saved when trainee clicked "Call")
14. **Assert type narrowing** — `assert isinstance(event, Message)`, `assert callback.bot is not None` in handlers for aiogram dynamic types
15. **Edit-only message updates** — `_edit_message()` in `render_card.py` tries `edit_message_text()`, catches `TelegramBadRequest`/`TelegramNotFound`/`TelegramForbiddenError`, logs and returns. No fallback `send_message`. `TelegramNetworkError` intentionally NOT caught (transient — propagates to fire-and-forget callback). If msg_id becomes stale (user deleted message, bot blocked) — recovery is via `/start`. Render chain no longer takes `RedisTraineeSession` parameter
16. **Three messages on /start (always full onboarding)** — /start ALWAYS sends all 3 onboarding steps (contacts, calling, disposition) regardless of returning trainee. No "Готовы продолжить?" shortcut. Message 3 ("Understood" button) → edited to batch. `msg_id` in Redis = message 3 ID. Messages 1–2 stay in chat permanently
17. **/start preserves batch** — `reconcile()` marks called + keeps assigned contacts (no release). `reset_keep_cursor()` clears batch/msg_id/onboarding. Call states NOT reset — preserved for batch resume. Old bot messages deleted via `delete_messages()` before reset. If no free contacts after onboarding — shows "Свободных контактов нет" + 🔄 Обновить button; clicking refresh retries load_batch
18. **Batch handlers use load_batch** — `on_understood`/`on_new_batch`/`on_refresh_batch` call `BatchService.load_batch(telegram_id)` which orchestrates: calc_start_position or resume_batch → get_batch → save to Redis. Handler receives `list[int] | None` (None = BatchExhaustedError → show empty state). `BatchService` has 6 deps (reader, call_marker, releaser, fetcher, call_state, role_reader)
19. **Card on_call marks WRONG_PHONE** — `on_call` calls `call_marker.mark_called(contact_id, "WRONG_PHONE")` before rendering error card
20. **Card on_refresh marks called** — when refresh finds a final result, calls `call_marker.mark_called(contact_id, state)` before re-rendering
21. **Disposition — no external sync** — `on_disposition` handler just does fetch → `apply_disposition()` → patch contact → `fire_and_forget_render()`. No Google Sheets background task (removed in Phase S1a). Potential pipeline (Phase S1b+) handles the "Потенциальные" workflow in its own topic.
22. **Call button after disposition** — `_CALL_AFTER_DISPOSITIONS` frozenset in `render_card.py`. After disposition selected, 📞 shown for: `not_talked`, `no_audio`, `no_answer`, `busy`. Hidden for remaining 9 dispositions
23. **✏️ Edit button (Mini App)** — `InlineKeyboardButton(web_app=WebAppInfo(url=...))` appears when `call_state.answered=True`. URL from `settings.call.webapp_url`. Hidden during disposition potential. PUT `/form/{id}` triggers card re-render after save (best-effort)
24. **CALL_ANSWER webhook** — `call_answer.py:handle_call_answer()`. Parses meta, sets `answered=True` in RedisCallState, re-renders card with ✏️ button. Same DI deps as CALL_END minus `call_marker`
25. **POST /api/webapp/error** — frontend error reporting. Accepts `ErrorReportRequest(message, stack?, url?, contact_id?)`. Auth via `get_telegram_user` (same as form). Rate limit: 10 errors/min per user via in-memory `TTLCache[int, int](maxsize=10_000, ttl=60)`. Logs `logger.error("webapp_error", ...)` → TelegramErrorHandler auto-forwards to error topic. No service layer — endpoint logs directly
26. **POST /api/webapp/contact** — create new contact. Auth via `get_telegram_user`. `ContactCreateRequest` body (name required, 1-5 phones). Creates contact with `status=assigned`, `disposition=manually_added`. No external sync (Google Sheets background task removed in Phase S1a). Returns `{ contact_id }`. Potential pipeline (Phase S1b+) will surface `manually_added` contacts in the "⭐ Потенциальные" topic instead.
27. **➕ Добавить анкету (batch keyboard)** — `WebAppInfo` button at bottom of `build_batch_keyboard()`. Opens Mini App with `?mode=create`. Shown when `webapp_url` is configured. Bilingual: RU "➕ Добавить анкету", UZ "➕ Anketa qo'shish". All batch handlers inject `Settings` and pass `settings.call.webapp_url`
## Phase S1b — thread-aware trainee router
28. **Trainee /start creates both topics** — `call_bot/features/trainee/handlers/start.py` injects `CallTopicEnsurer` + `PotentialTopicEnsurer` + `ContactSelectionReader` + existing `RedisTraineeSession` + `BatchFetcher` = 5 DI deps (exactly at the §2 cap). Flow: delete old messages → reconcile → reset_keep_cursor → `ensure_call_topic(tid)` → `send_onboarding(..., thread_id=...)` → if `has_candidates_in_pipeline` → `ensure_potential_topic(tid)` wrapped in `try/except TopicCreationError → logger.warning("topic_create_deferred")`. Any further DI additions MUST trigger extraction of `TraineeStartOrchestrator` service
29. **Potential /start handler** — `potential/features/potential_pipeline/handlers/start.py`: fires inside the `⭐ Потенциальные` topic. Asserts `message_thread_id is not None`. Calls `refresh_potential_work_message(tid)` (deletes stale placeholder), `session.save_thread_id(tid, thread_id)`, `render_empty_list(...)`. No list logic yet — S2 adds real rendering
30. **onboarding.send_onboarding thread_id kwarg** — optional `thread_id: int | None = None`. When provided, uses `bot.send_message(chat_id=tid, message_thread_id=thread_id, ...)` explicitly instead of `message.answer(...)` (which would inherit the root-DM thread). Required for topic-scoped onboarding after Phase S1b
31. **Disposition service triggers topic creation** — `DispositionService.apply_disposition` calls `self._potential_topic.ensure_potential_topic(telegram_id)` for `wants_program/thinking/manually_added` dispositions (module-level `_PIPELINE_DISPOSITIONS: frozenset` — avoid re-creating on hot path). `TopicCreationError` swallowed with `logger.warning` — disposition is already persisted, topic created on next trainee action
32. **Webapp contact endpoint — fire-and-forget topic ensure** — `POST /api/webapp/contact` schedules `asyncio.create_task(potential_topic.ensure_potential_topic(user.id), name=f"ensure-potential-topic-{user.id}")` after successful create. Strong-reference set `_pending_topic_tasks: set[Task]` + `add_done_callback` discards. `TopicCreationError` logged as warning (`topic_create_deferred_webapp`); unexpected exceptions logged with `exc_info`
## Phase S2 — potential list + card handlers
33. **Potential list + card handlers (Phase S2)** — `PotListPage` / `PotListOpen` / `PotCard` / `PotFilter` + `CardSG.viewing` FSM state. `contact_id` stored in FSM `state.data` on `PotListOpen`, read by every `PotCard` handler (never put `contact_id` on a `PotCard` callback payload — 64-byte limit + single source of truth). Disabled card actions (7 of 8: PERIOD/ANALYSES/OTHER/FINAL/HISTORY/RETURN_TO_QUEUE/ARCHIVE) use `popup_if` with shared string `MainCardTemplates.popup_feature_in_development()`. `BACK_TO_LIST` restores saved `page`/`filter` from `RedisPotentialSession.get_ui_state()`. Handler DI caps respected: `on_page`=2 (session, list_fetcher), `on_open`=3 (session, card_fetcher, state), `on_card_action`=3 (session, list_fetcher, state). `on_open` unwraps TaskGroup `ExceptionGroup` via `except* ContactNotFoundError` + flag variable (cannot `return` inside `except*`). Handler logic extracted to module-level `handle_pot_list_page/open/card_action/filter_stub` so unit tests can call them with AsyncMocks (mirrors S1b `test_start.py` style)
## Phase S4 — Track A (period + coke)
34. **Track A handler patterns (Phase S4)** — `PotCard.PERIOD` click routes INSIDE S2's `handle_pot_card_action` (aiogram "first match wins": a sibling router on `PotCard.filter(F.action == PERIOD)` never fires because S2's `PotCard.filter()` handler consumes the event first). Removed PERIOD from `_DISABLED_ACTIONS`. Added `card_fetcher: CardFetcher` DI to `on_card_action`. The PERIOD branch calls `handle_period_entry(callback, state, card_fetcher=..., enter_period_picker=...)` which dispatches by `track_a.kind`: EMPTY/CLOSED_* → `enter_period_picker` (opens DatePicker for new cycle), WAITING_PERIOD → render sub-period, COKE_ACTIVE → render sub-coke. Sub-card buttons (`PeriodSub` callback, prefix `psub`, 7 actions, ≤22 bytes packed) fire flow routers (coke_start_picker, period_reschedule_picker, period_cancel_flow, coke_stop_flow) or single-event handlers (sub_card_buttons: waiting_back / coke_back / coke_finish). `PeriodService` orchestrates all writes (6 methods, 6 narrow Protocols); handlers never call `CandidateEventsRepository.append` directly.
35. **Track A flow wiring (S4b — replaces S4 wire_track_a)** — each Track A flow is a `create_xxx_router() -> Router` factory taking no args (call_bot convention). The parent router INCLUDES the libs/flows sub-router (FSM transitions) AND registers consumer-owned SAVE/CANCEL/day-select handlers via `@inject` + `FromDishka[...]`. Registered from `potential/features/potential_pipeline/handlers/__init__.py::register_all` — the same place as S2 start/list/card routers. Discovery is the normal `auto_discover(container)` path in main.py lifespan; the S4 `wire_track_a` side-channel was deleted.
36. **Track A flow cancel preserves FSM data (Phase S4 PM-S4-3, S4b preserved)** — every consumer-registered CANCEL handler uses `await state.set_state(None)` instead of `state.clear()`. This preserves FSM data (including `contact_id`) so the handler can re-render a sub-card that reads `contact_id` from `data.get("contact_id", 0)`. PM-S3-4 (clear BEFORE on_save) still applies — SAVE handlers call `state.clear()` before business logic.
## libs/flows consumer contract
37. **`libs/flows/` FSM constructors register FSM transitions only; consumer owns SAVE/CANCEL via @inject.** Constructor (`create_text_input_llm_router`, `create_date_picker_router`, `create_preconfirm_router`) registers ONLY FSM transitions (entry → waiting_input / waiting_date → waiting_confirm / waiting_manual / waiting_manual_confirm). `on_save` / `on_selected` / `cancel_to` are NOT in the `*Config` dataclasses. `LLMNormalizer` is resolved via `@inject` + `FromDishka[LLMNormalizer]` INSIDE the `_on_input` handler of `libs/flows/text_input_llm.py` — constructor does not take `llm=` argument.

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

    All `create_xxx_router()` factories take NO arguments (call_bot convention). Middleware + filters go in `setup()` on the parent router. `ManagerAccessMiddleware` attached ONCE on parent; `ContentFilterMiddleware` attached per sub-router where needed (see middleware.md §19).

## Phase S5 — Track B (analyses + treatment + verdict + retake)

38. **Track B handler patterns (Phase S5)** — `PotCard.ANALYSES` click is delegated INSIDE S2's `handle_pot_card_action` (same "first match wins" rule as S4 PERIOD). `handle_analyses_entry(callback, state, *, card_fetcher, enter_analyses_picker, ...)` dispatches by `track_b.kind`: EMPTY/CLOSED_* → `enter_analyses_picker(is_retake=False)`; ANALYSIS_ACTIVE + `submitted_at is None` → `render_sub_analyses_waiting`; ANALYSIS_ACTIVE + `submitted_at != None` → `render_sub_analyses_result`; TREATMENT_ACTIVE → `render_sub_treatment`. Sub-card buttons use `TrackBSub` callback (prefix `trkb`, 12 actions, ≤22 bytes packed). 11 flow routers in `track_b/` registered after Track A in `handlers/__init__.py::register_all`.

39. **Mode-guard popups on cached pre-final keyboards (PM-S5-9)** — `handle_pot_card_action` checks `card.mode` BEFORE dispatching PERIOD/ANALYSES/OTHER/FINAL clicks. If `mode in {REJECTED, IN_PROGRAM, NOT_JOINED}`, returns immediately with `callback_answer.text = MainCardTemplates.popup_<mode>(...)`. Re-fetch is absorbed into the dispatch fetch (handler does only ONE `card_fetcher.fetch_card` per click). `_TRACK_ACTIONS` frozenset gates which actions trigger the guard. ARCHIVE / HISTORY in Mode 3 use dedicated stub popups (`popup_archive_coming_soon` / `popup_history_coming_soon`) — S6/S7 will replace stubs with real flows.

40. **Compound 2-stage flow pattern (PM-S5-6)** — `verdict_treatment_flow.py` + `treatment_prolong_flow.py` are the first 2-stage flows combining text input + date picker. Pattern: include `create_text_input_llm_router(text_cfg)` for stage 1 ONLY; do NOT include `create_date_picker_router`. Stage 1 SAVE handler stores normalized description in FSM data via `state.update_data(description_ru=..., description_uz=..., description_lang=..., description_normalized=...)` + `state.set_state(SG.waiting_end_date)` + manually emits a calendar via `build_calendar(lang).start_calendar()` + appends a CANCEL row + `edit_message`. Stage 1 SAVE does NOT call any AnalysisService method (no DB write — partial-flow safety: trainee can abandon between stages with no orphan events). Stage 2 calendar handler (`StateFilter(SG.waiting_end_date) + SimpleCalendarCallback.filter()`) reads the FSM data + calls the transactional service method (`record_verdict_treatment` / `prolong_treatment`). Stage 1 + Stage 2 CANCEL handlers re-render the source sub-card via `state.set_state(None)` (PM-S4-3 preserves FSM data so the cancelled sub-card can read `contact_id`).
