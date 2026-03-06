# Development Plan — Status Tracker
## Rule: Phase ↔ Rules sync (MANDATORY)
When adding a new phase, specify which `.claude/rules/*.md` and `CLAUDE.md` sections need updating after implementation. List exact files and what changes. This ensures rules always match the current code.
## Current Phase: 28.A
Source: `call-bot-architecture-plan.md`.
Full phase history: `git log --oneline`. Completed phases: 17–28.
## Phase 28.A (draft) — Fix Unitalk states + retry logic + TypedDict
**Goal:** Fix wrong Unitalk state names, change retry limit to 1, contact counts as "processed" only after retry, TypedDict for getter returns.
**Scope:**
### A. Fix Unitalk state names
- `_RETRYABLE_STATES`: `NO_ANSWER` → `NOANSWER`, `CANCEL` → `FAIL`
- `call_result_text()`: `"NO_ANSWER"` → `"NOANSWER"`, `"CANCEL"` → `"FAIL"`
- `call_result_cancel()` → `call_result_fail()`: text "Connection failed, you can retry"
### B. Retry = 1, processed only after retry
- `_MAX_RETRIES`: 2 → 1
- `status_icon()`: accepts `retry_count` + new logic:
  - `None` → ⬜ (not called)
  - `ANSWER` → ✅ (reached)
  - `NOANSWER/BUSY/FAIL`, retry=0 → 🔄 (needs retry)
  - `NOANSWER/BUSY/FAIL`, retry≥1 → 📵 (not reached, limit)
  - `WRONG_PHONE` / unknown → 📵
- `processed` count: contact is processed only if `ANSWER`, `WRONG_PHONE`, unknown, or retryable with retry≥1
- Button text: retry=0 → "📞 Call", retry≥1 → "📞 Retry call"
### C. ContactCardData TypedDict
- Define `ContactCardData(TypedDict)` in `features/trainee/types.py`
- Required keys: `contact_id`, `phone`, `name`, `card_text`, `has_result`, `show_call`, `show_retry`, `is_calling`, `show_back`
- Optional keys (`NotRequired`): `result_text`, `calling_text`
- `contact_card_getter_impl` returns `ContactCardData` instead of `dict[str, object]`
### D. BatchListData TypedDict
- Define `BatchListData(TypedDict)` in `features/trainee/types.py`
- Keys: `contacts`, `count`, `is_empty`, `all_processed`, `batch_header` (NotRequired), `batch_empty` (NotRequired)
- `batch_list_getter_impl` and `_empty_batch()` return `BatchListData`
### E. Fix upload tracker bug
- `on_csv_received`: when file is not `.csv` — `tracker.track(message.message_id)` is not called → file not deleted on Clear
- Add `await tracker.track(message.message_id)` before error response (line 52 in `upload.py`)
### F. Update unit tests
- Fix all test state strings: `NO_ANSWER` → `NOANSWER`, `CANCEL` → `FAIL`
- Add tests for new retry=1 logic, status_icon with retry_count, processed count
- Test type annotations: `result: ContactCardData = await ...`
### G. Strict scenario tests (test_manager_flow.py) — 100% flow coverage
Every test asserts: exact result text, ALL buttons (present AND absent), list icons.
New scenarios:
- **CALLING state**: after "Call" → text "Call in progress", no "Call"/"Retry"/"Back" buttons
- **ANSWER result**: text "✅ Reached (X sec)", no "Call"/"Retry", has "Back to list"
- **NOANSWER retry flow**: call → NOANSWER → text "📵 No answer" + "Retry" button + no "Call" → retry → ANSWER → "✅ Reached"
- **NOANSWER retry limit**: call → NOANSWER → retry → NOANSWER → no "Retry", only "Back to list"
- **BUSY retry flow**: same as NOANSWER
- **FAIL retry flow**: same as NOANSWER
- **List icons**: after ANSWER → ✅, after NOANSWER retry=0 → 🔄, after NOANSWER retry=1 → 📵
- **Processed count**: after NOANSWER retry=0 → "(0/1 processed)", after retry=1 → "(1/1 processed)"
- **Button text**: retry=0 → "Call", after retry → "Retry call"
- **WRONG_PHONE**: text "⚠️ Wrong number", no "Call"/"Retry", only "Back to list", icon 📵
- **Each SIP error**: exact error text (not just "⚠️"), correct buttons
- Fix `NO_ANSWER` → `NOANSWER` in `test_new_batch_after_all_processed_via_webhook`
Existing tests: add missing asserts on buttons and text (assert_last_bot_message_has_NO_button)
### Rules to update after Phase 28.A
- `project-structure.md` — update `types.py` description (add TypedDicts: ContactCardData, BatchListData)
- `handlers.md` #4 — mark as implemented for trainee getters
- `handlers.md` #19 — document: `when=` widget keys must match TypedDict, add retry button text logic
- `templates.md` — document Unitalk state mapping (ANSWER/NOANSWER/BUSY/FAIL), rename cancel→fail
- `testing.md` #13 — add: scenario tests must check exact text + all buttons (present AND absent)
### After all Unitalk phases: update CLAUDE.md
- Remove completed items from "Upcoming priorities" (Unitalk, batch lock, circular calling, manager separation)
## Phase 28 (done: 83b7563) — Retry + Error UX + Error Notifications
**Done:** Retry on Redis/Supabase, SIP errors on card (not popups), error topic notifications, drop per-manager sip_line. Sentry deferred to Phase 29.
**Scope:**
### A. Redis retry (`@stamina.retry`)
- `store_result()` — webhook writes result (loss = contact lost)
- `consume_results()` — getter reads result
- FSM helpers: `safe_get_data()`, `safe_update_data()`, `safe_set_state()` — wrappers over `state.*` with retry
- `FSMMessageTracker` — all `self._state.get_data()`/`update_data()` via same helpers
- `on=(ConnectionError, TimeoutError)`, attempts=3, timeout=5s
- Single module `call_bot/common/resilient_redis.py`
### B. Supabase retry
- Repository read operations (idempotent): `get_batch()`, `get_by_id()`, `get_active_by_role()`, `get_existing_phones()`
- Write operations: `bulk_insert()` — idempotent (ON CONFLICT), safe to retry
- `on=(httpx.ConnectError, httpx.TimeoutException)`, attempts=3
### C. SIP errors → text on card (not popup)
- `on_call_impl` returns `CallError(StrEnum)`: `SIP_NOT_FOUND`, `SIP_BUSY`, `WRONG_PHONE`, `API_DOWN`
- `on_call` handler: on error writes `call_error` to batch entry → getter shows text on card
- `contact_card_getter_impl`: reads `call_error` from batch entry → returns text + correct buttons
- Remove `callback.answer(error, show_alert=True)` — no popups
- **SIP not found**: "⚠️ Service error, will fix soon" + "Call" + "Back to list"
- **SIP busy**: "⚠️ Line busy, try in a few minutes" + "Call" + "Back to list"
- **Unitalk API down**: "⚠️ Telephony issues, try in 30 min" + "Call" + "Back to list"
- **Wrong number**: "⚠️ Wrong number, call the next ones" + only "Back to list". Set `unitalk_state="WRONG_PHONE"` → contact counts as processed (📵 in list)
### D. Remove `sip_line` from manager
- Delete `sip_line` from `Manager` model, `manager` table, `ManagerRepository`
- Get SIP from `Settings.trainee_sip_line` (env) — shared across all managers
- Remove `sip_line` from `dialog_data`, `onboarding_getter`, `batch_list_getter`, `start.py` FSM persistence
- Topic trainee card: remove SIP display
### E. Sentry integration
- `sentry-sdk` dependency
- DSN in `.env` (`SENTRY_DSN`)
- All unhandled errors → Sentry automatically
- Context: `telegram_id`, `contact_id`, `manager_id` via Sentry scope
### F. Managed Redis (Upstash) — config only
- Replace: `REDIS_URL=rediss://...upstash.io:6379` in `.env`
- No code changes — `Redis.from_url()` works with any URL
- Document in README
### Rules to update after Phase 28
- `error-handling.md` — add retry patterns (`@stamina.retry` on Redis, Supabase), SIP error UX (text on card, not popup)
- `project-structure.md` — add `common/resilient_redis.py`, update Redis section (Upstash), remove `sip_line` from Manager
- `handlers.md` — update SIP error handling (card text instead of popup), `WRONG_PHONE` status
- `templates.md` — new SIP error templates (card-based)
- `dependency-injection.md` — update providers (remove sip_line from manager provider)
- `CLAUDE.md` — remove Phase 29 from upcoming
## Phase 29 (draft) — Dev/Prod split
**Goal:** Separate dev and prod environments. Single `main.py` + config via env. Extract dev-only code from main.
**Scope:**
### A. Settings: env-based mode
- `Settings.environment: str = "dev"` — `dev` / `prod` / `test`
- `.env` — dev (local Redis, polling, ConsoleRenderer, seeds)
- `.env.prod` — prod (Upstash, webhook mode, JSONRenderer, Sentry, no seeds)
- `.env.test` — already exists for tests
- Launch: `ENV_FILE=.env.prod python main.py` or `ENVIRONMENT=prod`
### B. Extract startup/shutdown to `call_bot/bootstrap/`
- `call_bot/bootstrap/__init__.py` — `async def run(settings: Settings)` main entry point
- `call_bot/bootstrap/dev.py` — `dev_on_startup()` / `dev_on_shutdown()`: seeds, flushdb, ngrok, menu cleanup
- `call_bot/bootstrap/bot.py` — `create_bot()`, `create_dp()`, `setup_container()` — shared code
- `call_bot/bootstrap/webhook.py` — webhook server setup (aiohttp)
- `main.py` — minimal: `asyncio.run(bootstrap.run(get_settings()))`
### C. Behavior by environment
| | Dev | Prod |
|---|-----|------|
| Redis | `redis://localhost:6379` | `rediss://...upstash.io:6379` |
| Telegram | Polling | Polling (webhook Telegram later) |
| Logging | `ConsoleRenderer` | `JSONRenderer` |
| Sentry | Disabled | Enabled (Phase 28) |
| Seeds + flushdb | Yes | No |
| ngrok | Yes (if token) | No |
| Menu cleanup | Yes | No |
### D. `.env.prod` in `.gitignore`
- `.env.prod` contains prod secrets — do not commit
- `.env.prod.example` — template with empty values (committed)
### Rules to update after Phase 29
- `project-structure.md` — add `bootstrap/` package, update `main.py` description
- `CLAUDE.md` — document `ENV_FILE` / `ENVIRONMENT` usage
- `dependency-injection.md` — update composition root location (bootstrap/bot.py)
## Phase 30 (draft) — Per-user i18n via Telegram language_code
**Goal:** Show texts in user's language (ru/uz) automatically via `language_code` from Telegram, instead of global `bot_lang`.
**Scope:**
### A. ContextVar in `i18n.py`
- Replace `get_settings().bot_lang` with `ContextVar[str]` with default `"ru"`
- `_t()` reads from `ContextVar` instead of Settings
- `_plural()` — selects `_plural_ru` / `_plural_uz` by current language
- Delete `bot_lang` from `Settings` (no longer needed)
### B. LangMiddleware
- `call_bot/middleware/lang.py` — `LangMiddleware(BaseMiddleware)`
- Reads `event.from_user.language_code`, sets `_lang_var.set("uz" if code.startswith("uz") else "ru")`
- Registration: `dp.message.outer_middleware()` + `dp.callback_query.outer_middleware()` — global on dispatcher
- Add to `get_global_middleware()` list
### C. Update templates
- Verify all `_t()` calls work with ContextVar
- Topic templates (Russian-only) — not affected
### D. Tests
- Unit: `_t()` returns correct text by ContextVar value
- Unit: LangMiddleware sets correct language by `language_code`
- Integration: handler receives text in user's language
### Rules to update after Phase 30
- `project-structure.md` — add `middleware/lang.py`
- `middleware.md` — document LangMiddleware
- `templates.md` — update: language determined per-user, not globally
- `CLAUDE.md` — remove `bot_lang` from Settings description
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
