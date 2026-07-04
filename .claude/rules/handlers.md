# Handlers
## Feature lifecycle
Features register `@router.startup()` / `@router.shutdown()` in `setup()` for init/cleanup.
## CRITICAL
1. **Handlers are thin** — parse input → call service → send response; zero business logic. If a handler has 5+ steps of orchestration (get data → call API → handle error → write state → render), extract a service.
2. **Max 5 DI deps per handler** — 6+ `FromDishka[...]` parameters means too many responsibilities. Extract a coordinator service.
3. **No Telegram types in services** — pass primitives (`int`, `str`, `list[int]`), never `Message` / `CallbackQuery` / `User`.
4. **Trainee: callback handlers + render** — `TraineeAction(CallbackData)` for trainee actions; render via `_edit_message()`. No aiogram-dialog.
5. **Descriptive DI parameter names** — `trainee_session` not `session`, `contact_caller` not `caller`. Name must tell what the dep IS without reading the type annotation.
## HIGH
6. **Feature auto-discovery** — `auto_discover()` scans subpackages for `setup() -> Router`. `PRIORITY` dict controls ordering. No manual registration in main.py.
7. **FSM storage = Redis** — `RedisStorage.from_url(settings.redis_url)`. State persists across restarts.
8. **FSMStrategy.USER_IN_TOPIC** — set on Dispatcher for FSM key isolation. Key = `(chat_id, user_id, thread_id)`.
9. **Sub-routers per flow** — multi-flow features create `handlers/` with one Router per flow. Common middleware on parent (inherited). `register_all(router)` includes all sub-routers.
10. **Sub-router order matters** — `include_router()` order = handler priority. Command handlers (`/start`) BEFORE content-filter sub-router, otherwise filter blocks commands.
11. **`@inject` AFTER `@router`** — Dishka `@inject` decorator goes AFTER `@router.message(...)` / `@router.callback_query(...)`.
12. **Callback answer pattern** — `CallbackAnswerMiddleware(pre=True)` auto-answers all callbacks. Handlers WITH dynamic text use `@flags.callback_answer(pre=False)` between `@router` and `@inject`, plus `callback_answer: CallbackAnswer` parameter, set `.text`. Decorator order CRITICAL: `@router` → `@flags` → `@inject` → `async def`.
13. **Background render** — `fire_and_forget_render()` for edit_message handlers. NOT for send_message handlers that need msg_id back. Strong-reference set + `add_done_callback` for error logging.
## MEDIUM
14. **Error handling: expected vs unexpected** — expected business errors catch in handler → reply to user. Unexpected propagate to `TelegramErrorMiddleware`. Catch `ContactNotFoundError`, show alert via `callback.answer()`.
15. **CallbackData prefix uniqueness** — every `CallbackData` class has a unique prefix. Before adding a new one, `grep -r 'prefix=' */callbacks.py` to verify no collision. 64-byte serialization budget — pick short prefixes for high-cardinality classes.
16. **Webhook handler** — FastAPI route with `DishkaRoute` + `FromDishka[Type]`. `_verify_secret` via `Depends()`. Reads per-user state via injected services, never directly from Redis in the route function.
17. **Assert type narrowing** — `assert isinstance(event, Message)`, `assert callback.bot is not None` for aiogram dynamic types.
18. **Edit-only message updates** — `_edit_message()` tries `edit_message_text()`, catches `TelegramBadRequest` / `TelegramNotFound` / `TelegramForbiddenError`, logs and returns. No fallback `send_message`. `TelegramNetworkError` NOT caught (transient — propagates to fire-and-forget callback). Stale msg_id recovery is via `/start`.
19. **/start full onboarding** — always sends 3 onboarding messages regardless of returning trainee. Old bot messages deleted via `delete_messages()` before reset. Empty-state placeholder + 🔄 Обновить when batch is exhausted.
20. **Card on_call marks WRONG_PHONE** before rendering error card.
21. **Card on_refresh marks called** when refresh finds a final result, before re-rendering.
22. **Disposition — no external sync** — `on_disposition`: fetch → `apply_disposition()` → patch contact → fire-and-forget render.
23. **Call button after disposition** — `_CALL_AFTER_DISPOSITIONS` frozenset whitelists which dispositions still show 📞 (currently `not_talked`, `no_audio`, `no_answer`, `busy`).
24. **Mini App buttons** — `InlineKeyboardButton(web_app=WebAppInfo(url=settings.call.webapp_url))` when `call_state.answered=True`. PUT `/form/{id}` triggers card re-render after save (best-effort).
25. **POST /api/webapp/error** — frontend error reporting. Auth via `get_telegram_user`. Rate limit 10/min per user via in-memory `TTLCache`. Logs `logger.error("webapp_error", ...)` → TelegramErrorHandler. No service layer — endpoint logs directly.
26. **POST /api/webapp/contact** — create contact with `status=assigned`, `disposition=manually_added`. Validates 1-5 phones. Returns `{ contact_id }`.
## Trainee /start
27. **/start drains old + installs main message.** Flow: drain legacy keyboard anchor → batch-delete tracked `cleanup_msg_ids` in chunks of 100 (Bot API limit), suppressing `TelegramBadRequest` / `TelegramNotFound`; `TelegramForbiddenError` propagates → reconcile batch → reset session (preserves cursor + call states) → load_batch → install anchor + main, save both ids in Redis AND track in `cleanup_msg_ids` for next /start.
28. **Tab-switch callback handler.** Single `@router.callback_query(TabSwitch.filter())` delegates to `TabRenderCoordinator.switch_tab(tid, target=callback_data.to)`. On already-active tap, sets `callback_answer.text` for the toast. Module-level handler function extracted for direct test invocation.
29. **Card handlers track `current_contact_id`.** `on_contact` saves it after a successful card fetch; `on_back` clears it (None). Webhook uses this field via `WebhookCardRenderer.render_if_active` to decide whether to render.
## Potential pipeline handlers
30. **List + card handlers.** `PotListPage` / `PotListOpen` / `PotCard` / `PotFilter` callbacks + `CardSG.viewing` FSM state. `BACK_TO_LIST` restores saved `page` / `filter` from `RedisPotentialSession.get_ui_state()`. `on_open` unwraps TaskGroup `ExceptionGroup` via `except* ContactNotFoundError` + flag variable (cannot `return` inside `except*`).
31. **Track-action dispatcher pattern.** Action clicks (`PERIOD`, `ANALYSES`, etc.) delegate INSIDE the parent card-action handler — aiogram's "first match wins" routing makes a sibling router on a narrower filter never fire (the broader filter consumes the event first). Each delegate dispatches by track-state kind: empty / closed → enter picker, active → render sub-card. Sub-card buttons use a per-track `*Sub` CallbackData class.
32. **Mode-guard popups for cached pre-final keyboards.** Card dispatch checks `card.mode` BEFORE dispatching action clicks. Finalized modes return immediately with a popup. Single `card_fetcher.fetch_card` per click — guard fetch is the only one.
33. **Flow-cancel preserves FSM data.** Every consumer-registered CANCEL handler uses `await state.set_state(None)` instead of `state.clear()` — preserves FSM data so the handler can re-render the source sub-card. SAVE handlers call `state.clear()` BEFORE business logic (idempotent retries).
34. **Flow-cancel MUST carry `StateFilter`.** Every CANCEL handler `@parent.callback_query(FlowStepCb.filter(F.step == FlowStepAction.CANCEL))` MUST add `StateFilter(<flow_SG.state>)` adjacent to the FlowStepCb filter. Without it, "first match wins" routing fires the WRONG handler when multiple flows share the same callback prefix — manifests as `AssertionError: state.expected is not None`. For preconfirm flows reachable from BOTH `waiting_input` AND a `step0_suggestions` state, include both. Drift-lock: `tests/apps/potential/features/potential_pipeline/handlers/test_cancel_handlers_have_state_filter.py` source-greps every flow file.
35. **PotCard dispatch reads `contact_id` from session, not FSM.** Every `PotCard` action handler, every track dispatcher, and history handlers MUST read `contact_id` from `RedisPotentialSession.get_ui_state(tid)["opened_contact_id"]`, never from `state.get_data()`. FSM is wiped by every compound-flow `state.clear()`; the session-backed field outlives those clears.

    **Two-store split (do not collapse):**
    - FSM `state.data["contact_id"]` — per-flow scratch. Write in flow ENTRY handlers. Read by date-picker SAVE / text-input LLM SAVE. Cleared by `state.clear()` at SAVE / CANCEL boundaries.
    - `RedisPotentialSession.opened_contact_id` — per-card-view scratch. Write on `PotListOpen`. Cleared on `BACK_TO_LIST` and on deactivation.

    Drift-lock: `tests/apps/potential/features/potential_pipeline/handlers/test_card_no_fsm_read.py` source-greps the dispatch files for `state.get_data()` / `*.get("contact_id")`. New dispatchers must be added to its `_SCOPE` tuple.
## libs/flows consumer contract
36. **Flow constructors register FSM transitions only; consumer owns SAVE/CANCEL via `@inject`.** `create_text_input_llm_router` / `create_date_picker_router` / `create_preconfirm_router` register FSM transitions only — `on_save` / `on_selected` / `cancel_to` are NOT in their `*Config` dataclasses. `LLMNormalizer` is resolved via `@inject` + `FromDishka[LLMNormalizer]` INSIDE the flow's `_on_input` handler, not via constructor argument. `create_xxx_router()` factories take NO arguments — middleware + filters go in `setup()` on the parent. `ManagerAccessMiddleware` attached ONCE on parent. `ContentFilterMiddleware` is global; features call `content_mw.register(state, rule)` for each `waiting_input` / `waiting_manual` state (drift-locked by `tests/libs/middleware/test_content_filter_drift.py`).
37. **Compound 2-stage flow pattern (text + date).** Single trainee action needs both text input and date pick. Stage 1: include `create_text_input_llm_router(text_cfg)` ONLY. Stage 1 SAVE handler stores normalized fields in FSM via `state.update_data(...)` + `state.set_state(SG.waiting_end_date)` + manually emits a calendar via `build_calendar(lang).start_calendar()` + appends a CANCEL row + `edit_message`. **Stage 1 SAVE writes ZERO DB events** — partial-flow safety: trainee can abandon between stages with no orphan events. Stage 2: calendar handler `StateFilter(SG.waiting_end_date) + CalendarCallback.filter()` (from `libs.telegram.calendar`) reads FSM data + calls the transactional service method. Stage 2 SAVE renders the **main card** (compound nav: SAVE → main, CANCEL → source sub-card). Both CANCEL handlers re-render the source sub-card via `state.set_state(None)`.
38. **LLM-failure surface.** LLM-failure surface is the SOURCE surface (sub-card or main card) with a severity-routed `⚠️` banner appended (`ClaudeStreamingTemplates.classify_error` in `libs/templates/claude_streaming.py` → `ClassifiedError`; transient → `logger.warning`/banner-only, serious → `logger.error`/error-topic). No event written; trainee re-enters via the same flow.
39. **Per-action text-input prompts.** Each consumer flow supplies its OWN per-step prompt text — imperative for the LLM/text step (e.g. «Укажите причину отмены»), a question/label for the calendar step (e.g. «Когда сдала анализы?»). `flow_prompt_text_input` from `libs.templates.flows` remains only as the generic fallback when a flow has no per-action text. Per-flow prompt definitions are ALLOWED (the former unified-prompt mandate is reversed; the `test_unified_prompt_drift.py` drift-lock is removed).
40. **Canonical payload keys.** Protocol parameters and service-write payloads use ONLY `full_ru` / `full_uz`. Compound-flow FSM stash keys use the same names. (`short_ru`/`short_uz` are LEGACY — old persisted events may carry them; folds keep a read fallback, but NO writer may emit them.)
## New feature package checklist (MANDATORY)
A new top-level feature package (`<project>/features/<name>/`) is complete ONLY with ALL of:
- `setup() -> Router` discovered by `auto_discover()` (§6); priority registered if order matters.
- Access layer — `ManagerAccessMiddleware` on the parent for internal/private surfaces, OR an inverse `NotManager` filter at HIGHEST priority for PUBLIC surfaces (see `middleware.md`).
- `PrivateChatFilter` on the parent (message + callback) for DM surfaces.
- `templates.py` — every user-facing string via `_t(ru, uz)` + a UZ-branch test; no strings in handlers.
- `content_mw.register(state, ContentRule(...))` for every `waiting_*` state (drift-locked).
- DI provider in its OWN file under `<project>/providers/` — zero edits elsewhere.
- Structured logging per `.claude/rules/logging.md` (`module` tag, `flow_run_id`, `*_started`/`*_completed`, behavioural capture at INFO).
- Behavioural capture is inherited from `BehaviourLogMiddleware` (no manual raw logging in handlers); the feature emits only business events carrying `manager_id` + `contact_id` + `flow_run_id`. Drift-locked.
- Tests mirroring source under `tests/<project>/features/<name>/`: unit + handler-integration via `MockTelegramBot` + one E2E happy-path & one failure-path.
- Business spec `docs/<project>/<name>.md` (phase's final task).
- No cross-project imports — shared code in `libs/`.
