# Development Plan — Status Tracker
## Rule: Phase ↔ Rules sync (MANDATORY)
When adding a new phase, specify which `.claude/rules/*.md` and `CLAUDE.md` sections need updating after implementation. List exact files and what changes. This ensures rules always match the current code.
## Current Phase: done (all phases complete)
Source: `call-bot-architecture-plan.md`.
Full phase history: `git log --oneline`. Completed phases: 17–35.
## Phase 35 — Poller monitoring button + onboarding instruction update ✅ (8600980)
**Problem:** `_active_pollers` tasks run `while True` in memory with no visibility. Owner needs monitoring. Onboarding instruction doesn't describe new call flow.
**Solution:** Extract poller registry to `common/active_pollers.py` with `PollerInfo(NamedTuple)`. Add "📡 Поллеры" topic menu button showing active poller count + elapsed time. Rewrite `help_instruction()` with full 9-step call flow description.
### Rules updated
- `project-structure.md`: added `common/active_pollers.py`, `handlers/monitor.py`, `templates/monitor.py`
- `handlers.md` #22: poller registry now in `common/active_pollers.py`
- `topic-handlers.md` #11: read-only callback handler pattern
## Phase 34 — Webhook polling fallback + cancel button ✅ (3bc238c)
**Problem:** Unitalk webhook sometimes doesn't arrive (ngrok instability, network issues). Card stays stuck in "Звонок идёт..." forever — trainee can't continue working, /start blocked by call protection.
**Solution:** Two parts:
1. **Polling fallback** — after successful `direct_call()`, background task polls Unitalk `api/history/get` every 20 sec (`while True`). If final result found → write to Redis + redraw card. If webhook already delivered result (check Redis first) → exit silently. Poller is insurance for lost webhooks
2. **Cancel button** — "❗❗❗ Сбросить ожидание" button in CALLING state. Trainee can cancel anytime → card returns to INITIAL with call/retry button
### API response format (tested 2026-03-08)
See `.claude/rules/unitalk-api.md` for full reference. Key findings:
- **Final status rule:** `state is not None AND seconds_full_time > 0`
- `state=null, secondsFullTime=0` → ringing (not final, keep polling)
- `state="ANSWER", secondsFullTime=0` → call in progress (not final, keep polling)
- `state="ANSWER", secondsFullTime>0` → answered, call finished (final)
- `state="NOANSWER", secondsFullTime>0` → no answer, call finished (final)
- Unknown `state` with `secondsFullTime>0` → treat as final, getter shows fallback text
- `exactPhone` accepts array `[phone]` — use array format
- `to` field is array `["998..."]`, not string
- `meta` field contains `"contact_id:telegram_id"` when called via `direct_call()`
### Architecture
- **`BgManagerFactory`** — module-level getter/setter in `common/bg.py`. `set_bg_factory()` in `main.py` after `setup_dialogs()`, `get_bg_factory()` in poller. Single object, entire runtime
- **ISP protocols** — `CallHistoryReader` (UnitalkService), `CallResultPoller` (CallPollerService). Each = one use-case
- **APP scope** for poller deps — `UnitalkService`, `WebhookResultStore` already APP, `CallPollerService` also APP
- **`_active_pollers: dict[int, Task]`** — module-level in `contact_card.py`. `contact_id → Task`. Used for cancel on retry and on "Отменить" button press
- **`while True` loop** — poller runs until result found, task cancelled, or bot shuts down. No safety limit — cancel button is the escape hatch
- **Bot restart + lazy poller restart** — state in Redis. Getter calls `consume_results()` on card open. If webhook arrived while bot was down → result in Redis, card updates. If no result in Redis AND `call_initiated_at` is set AND `contact_id not in _active_pollers` → getter launches new poller automatically. Trainee opens card → poller restarts → finds result → card updates. Fallback: "❗❗❗ Сбросить ожидание" button
### Flow details
**First call** (`on_call`):
1. `_handle_call_attempt()` calls `on_call_impl()` → Unitalk `direct_call()`
2. Success → `call_initiated_at = time.time()` written to **batch entry** (dialog_data) AND **FSM state** (Redis). FSM state blocks /start
3. Launch poller: `_active_pollers[contact_id] = create_task(poller.poll_until_result(...))`
4. Card transitions to CALLING: text "Звонок идёт..." + "❗❗❗ Сбросить ожидание" button
5. Result arrives (webhook or poller) → getter sees `unitalk_state` → DONE state with result
**Retry** (`on_retry`):
1. `on_retry_impl()` → resets `unitalk_state=None`, removes `call_initiated_at`, increments `retry_count`
2. **Cancel old poller**: `_active_pollers[contact_id].cancel()` if exists
3. `_handle_call_attempt()` → new `direct_call()` → new `call_initiated_at` → new poller
4. Card in CALLING with "❗❗❗ Сбросить ожидание"
**Cancel call** (`on_cancel_call`):
1. Cancel poller: `_active_pollers[contact_id].cancel()` if exists
2. Clear `call_initiated_at` in batch entry: `entry.pop("call_initiated_at", None)`
3. Clear `call_initiated_at` in FSM state: `await state.update_data(call_initiated_at=None)`
4. `switch_to(ManagerSG.contact_card)` → getter sees no `call_initiated_at`, no `unitalk_state` → INITIAL
5. Button: "Позвонить" (retry_count=0) or "Перезвонить" (retry_count>0)
### Tasks
1. **NEW `common/bg.py`**: `set_bg_factory()` / `get_bg_factory()`. **CHANGE `main.py`**: `bg_factory = setup_dialogs(dp)` → `set_bg_factory(bg_factory)` → pass `bg_factory` to `create_webhook_app()`
2. **CHANGE `services/protocols.py`**: add `CallHistoryReader` protocol: `get_call_history(phone, date_from, date_to) -> list[HistoryEntry]`. `HistoryEntry` frozen dataclass: `unitalk_state: str | None`, `seconds_full_time: int`, `seconds_talk: int`, `meta: str | None`, `date: str`
3. **CHANGE `services/unitalk_service.py`**: add `get_call_history()` method. POST `api/history/get` with `dateFrom`, `dateTo`, `limit=5`, `exactPhone=[phone]`. `@stamina.retry(on=UnitalkError)`. **CHANGE `providers/unitalk.py`**: add `CallHistoryReader` to `AnyOf`
4. **CHANGE `webhook/models.py`**: add `HistoryCallEntry` Pydantic model for history API response (fields: `state: str | None`, `secondsFullTime: int`, `secondsTalk: int`, `meta: str | None`, `date: str`, `to: list[str]`)
5. **CHANGE `services/protocols.py`**: add `CallResultPoller` protocol: `poll_until_result(phone, contact_id, telegram_id, bot) -> None`
6. **NEW `services/call_poller.py`**: `CallPollerService` with deps `CallHistoryReader`, `WebhookResultWriter`, `Settings`. `while True`: check Redis (idempotent exit) → query history with `dateFrom=call_initiated_at` → find call matching phone → check final status (`state is not None AND seconds_full_time > 0`) → `store_result()` + `get_bg_factory().bg().update({})` → stop. `asyncio.sleep(20)` between iterations. Logs: `poll_attempt`, `poll_result_found`, `poll_no_result`, `poll_already_in_redis`, `poll_cancelled`
7. **NEW `providers/call_poller.py`**: `CallPollerProvider` APP scope, `AnyOf[CallPollerService, CallResultPoller]`
8. **CHANGE `contact_card.py`**: module-level `_active_pollers: dict[int, Task]`. Launch in `_handle_call_attempt()` after success. Cancel in `on_retry()` before new call. `add_done_callback` removes from dict
9. **CHANGE `contact_card.py`**: getter returns `show_cancel=True` when `is_calling=True`. New `CANCEL_BUTTON = Button(text=Const(btn_reset_waiting()), id="cancel_call", on_click=on_cancel_call, when="show_cancel")`. Handler `on_cancel_call`: cancel poller → clear `call_initiated_at` in batch + FSM → `switch_to(contact_card)`
10. **CHANGE `templates.py`**: add `btn_reset_waiting()` — bilingual "❗❗❗ Сбросить ожидание" / "Qo'ng'iroqni bekor qilish"
11. **Tests**: unit for `CallPollerService` (mock all deps), unit for `on_cancel_call`, unit for cancel-on-retry flow, getter tests for `show_cancel` flag
### Error handling
- **Unitalk API errors in poller** → `notify_error_topic()` (outside middleware scope, same as webhook handler)
- **Redis transient errors** → `stamina.retry` on `store_result()` / `consume_results()`
- **Task cancelled** (retry/shutdown/cancel button) → `CancelledError` re-raised cleanly
- **Idempotent** → webhook + poller both write to same Redis hash, poller checks Redis first on each iteration
### Deferred (asked Unitalk devs 2026-03-08)
Question: `direct_call` succeeded, Unitalk started calling, call broke on their side. Will there be a record in `api/history/get` with FAIL/CANCEL status? Or can the call disappear from history? Answer does NOT block implementation — cancel button is the escape hatch for any edge case.
### Rules to update after implementation
- `error-handling.md`: polling fallback pattern (background task → `notify_error_topic()`)
- `handlers.md`: polling task lifecycle, `BgManagerFactory` via `common/bg.py`, cancel button pattern
- `project-structure.md`: new files (`common/bg.py`, `services/call_poller.py`, `providers/call_poller.py`)
- `main.md`: `set_bg_factory()` after `setup_dialogs()`
- `unitalk-api.md`: already created
## Phase 35 — Poller monitoring button + onboarding instruction update
**Problem:** `_active_pollers` tasks run `while True` in memory. If a bug causes tasks to not clean up, they accumulate silently → memory leak. Owner needs visibility. Also, onboarding instruction text doesn't describe the new call flow (cancel button, retry, polling).
**Solution:** Two parts:
1. **Poller monitoring** — topic menu button shows active pollers count and elapsed time. No kill button — manual intervention if needed
2. **Instruction text update** — rewrite `help_instruction()` to describe full card flow: call → waiting → result/retry/cancel
### Part 1: Poller monitoring
**Architecture:**
- **`common/active_pollers.py`** — module-level registry, replaces `_active_pollers` from `contact_card.py`. Stores `dict[int, PollerInfo]` where `PollerInfo = namedtuple("PollerInfo", ["task", "started_at", "phone", "telegram_id"])`. Functions: `register_poller(contact_id, task, phone, telegram_id)`, `unregister_poller(contact_id)`, `get_active_pollers() -> dict[int, PollerInfo]`, `cancel_poller(contact_id) -> bool`
- **`contact_card.py`** — import from `common/active_pollers.py` instead of local `_active_pollers` dict. `register_poller()` in `_handle_call_attempt()` after success. `cancel_poller()` in `on_retry()` and `on_cancel_call()`. `add_done_callback` calls `unregister_poller()`
- **Topic handler** — new menu button "Поллеры" in `MENU_ITEMS`. Handler: `get_active_pollers()` → format message with count, per-poller info (contact_id, phone, elapsed time). If empty → "Нет активных поллеров"
- **Template** — `MonitorTemplates` in `features/topic/templates/monitor.py`: `poller_list(pollers)`, `no_active_pollers()`, `btn_pollers()`
### Part 2: Instruction text update
**CHANGE `templates.py:help_instruction()`** — rewrite to describe full card flow:
- /start → list of contacts
- Click contact → card with details
- "Позвонить" → call starts, card shows "Звонок идёт..."
- Wait for result — card updates automatically (answered/not answered/busy)
- If not answered → "Перезвонить" button (one retry)
- If card stuck → "❗❗❗ Сбросить ожидание" button → returns to initial state
- When all contacts processed → "Новый список"
Bilingual (ru + uz). Detail each button and what it does.
### Tasks
1. **NEW `common/active_pollers.py`**: `PollerInfo`, `register_poller()`, `unregister_poller()`, `get_active_pollers()`, `cancel_poller()`
2. **CHANGE `contact_card.py`**: replace local `_active_pollers` with imports from `common/active_pollers.py`
3. **CHANGE `features/topic/menu.py`**: add "Поллеры" to `MENU_ITEMS`
4. **NEW `features/topic/handlers/monitor.py`**: `monitor_router` with `on_pollers` handler
5. **NEW `features/topic/templates/monitor.py`**: `MonitorTemplates`
6. **CHANGE `features/topic/handlers/__init__.py`**: register `monitor_router`
7. **CHANGE `templates.py`**: rewrite `help_instruction()` with full card flow description
8. **Tests**: unit for `active_pollers` registry, unit for monitor handler
### Rules to update after implementation
- `project-structure.md`: new files (`common/active_pollers.py`, `features/topic/handlers/monitor.py`, `features/topic/templates/monitor.py`)
- `handlers.md`: poller registry in `common/`
- `topic-handlers.md`: monitor button (no FSM state needed, read-only handler)
## Plan Quality Checklist (MANDATORY)
Before writing any implementation plan (`docs/plans/`), read these global skills FIRST:
- `~/.claude/skills/python-design-patterns/SKILL.md` — patterns, SOLID, no God classes, no unnecessary abstractions
- `~/.claude/skills/python-performance/SKILL.md` — optimal data structures, no O(n²), lazy vs eager, caching
- `~/.claude/skills/supabase-postgres-best-practices/SKILL.md` — indexes on WHERE/JOIN/FK, data types, N+1, keyset pagination
Then write the plan applying this knowledge. Skipping is **not allowed**.
## Workflow
- One phase = one clean session
- Plan checklist BEFORE writing code (see above)
- Full cycle after phase: /lint → /test → /test-quality → /audit → /commit → /progress
- Minimal cycle for small fixes: /lint → /test → /commit
- Do NOT start the next phase without /clear — stale context causes mistakes
