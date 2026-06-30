# Middleware (aiogram)
## CRITICAL
1. **Two placement levels** — parent router middleware = access gate (runs on ALL updates); sub-router middleware = scoped logic (only updates reaching that sub-router). Parent MW inherits to children automatically.
2. **Specify update types explicitly** — `router.message.outer_middleware(mw)` + `router.callback_query.outer_middleware(mw)` separately. Don't assume one covers both.
3. **BaseMiddleware for cross-cutting** — access control, logging context, error handling. `BaseFilter` for per-handler conditions (role checks, chat type). Middleware = always runs; Filter = opt-in.
4. **Outer MW runs BEFORE router filters** — aiogram order: outer middleware → router filters → handler filters → handler. If middleware does DB / API calls, duplicate critical router filters (e.g. `chat.type`) as an early return in the middleware to avoid wasted work.
## HIGH
5. **Access gate pattern** — middleware on parent router checks permissions (DB / cache), injects user data into `data["key"]`. Denied CallbackQuery → `callback.answer(text, show_alert=True)`. Denied Message → reply + `schedule_delete()` (or ignore in private chat).
6. **Content filter is GLOBAL.** Single `ContentFilterMiddleware` instance constructed in `main.py::create_dp` and attached to `dp.message.outer_middleware` (NOT `dp.update.outer_middleware` — that level sees `event=Update`, not `Message`). `LangMiddleware` and aiogram's built-in `FSMContextMiddleware` both live on `dp.update.outer_middleware` and run BEFORE event-type dispatch, so `_lang_var` and `data["state"]` are ready when the filter fires. Instance stashed on `dp["content_filter_mw"]` for feature `register_all` access. Each feature registers its `<state, ContentRule>` pairs at startup via `content_mw.register(state, rule)`. Logic: text/caption starting with `/` bypasses filter (commands always reach handlers); `state=None` → block with `default_msg`; `state` set + rule found → check `event.content_type in rule.allowed`; `state` set + no rule → pass through. Conflicting registration (same state, different rule) raises `ValueError` → startup fails loudly. **Disallowed `content_type`** → reply with the per-state bilingual text, then `schedule_delete` removes BOTH the user message and the bot reply after 3s (default delay); each `waiting_*` state declares its allowed types (text / video / both) via its `ContentRule`.
7. **TTLCache for BOTH denied AND allowed users** — `_denied: TTLCache(maxsize=10_000, ttl=86400)` for denied IDs; `_allowed: TTLCache[int, Manager](maxsize=1_000, ttl=60)` for active users. Without positive cache, every button click = DB query + Dishka container creation. 60s TTL = balance between freshness (deactivation in ≤60s) and performance.
8. **DI in middleware** — resolve from Dishka container: `container = data["dishka_container"]; service = await container.get(Protocol)`. Never store request-scoped deps on the middleware instance.
## MEDIUM
9. **Middleware ordering** — registration order = execution order on the same router (first registered = outermost). Put error handling outermost, logging next, access checks innermost.
10. **Context propagation** — `bind_contextvars()` in logging middleware; available downstream via `merge_contextvars` in structlog chain. No manual passing.
11. **`schedule_delete()` for cleanup** — `common/schedule_delete.py` shared utility. Always fire-and-forget with error suppression (message may already be deleted). **Unified transient-reply rule:** every transient bot reply — both the content-filter type-block AND a handler-level validation error (wrong value, e.g. letters for age / bad phone) — deletes BOTH the user's offending message and the bot reply after 3s (default delay). The persistent step prompt stays, so the user retries on a clean screen. Same behaviour for "wrong type" (middleware) and "wrong value" (handler).
12. **Middleware location** — dispatcher middleware (error, logging, lang) in `libs/middleware/dispatcher/`. Feature middleware (manager_access) in `libs/middleware/feature/`. Dialog middleware (content_filter) in `libs/middleware/dialog/`.
13. **ThrottleMiddleware** — `libs/middleware/dispatcher/throttle.py`, on `dp.callback_query.middleware()`. In-memory `TTLCache(1s, maxsize=10_000)` keyed by `(user_id, callback_data)`. Set on entry, removed in `finally`. ~50ns per check.
14. **CallbackAnswerMiddleware** — `aiogram.utils.callback_answer.CallbackAnswerMiddleware(pre=True)`, registered on `dp.callback_query.middleware()` BEFORE `ThrottleMiddleware`. Auto-answers all callback queries instantly. Handlers needing dynamic text use `@flags.callback_answer(pre=False)` + `callback_answer: CallbackAnswer` parameter.
15. **`events_isolation`** — `Dispatcher(..., events_isolation=storage.create_isolation())`. Prevents parallel handlers for the same FSM key: second click waits for first handler (up to 60s). Critical for LLM flows and multi-step transactions. Tests using `MemoryStorage` fall back to `SimpleEventIsolation()` via `getattr(storage, "create_isolation", None)`.
16. **RedisStorage 7-day TTL** — `state_ttl=timedelta(days=7)`, `data_ttl=timedelta(days=7)`. Safety net for abandoned FSM flows — handlers still MUST call `state.clear()` on terminal paths; this TTL only catches forgotten edges.
## Feature router security checklist (MANDATORY)
Every top-level feature router registered via `auto_discover()` MUST install the correct stack or it's a security/UX regression.

| Surface | Access middleware | Chat filter | Content filter |
|---|---|---|---|
| Private DM (apps/call_bot trainee + apps/potential potential_pipeline) | `ManagerAccessMiddleware` (role check) | `PrivateChatFilter` | `ContentFilterMiddleware` is GLOBAL — wired in `main.py::create_dp`; features only register their state-specific `ContentRule`s via `content_mw.register(...)` in `register_all` |

Rules:
- `ManagerAccessMiddleware` — ONCE on parent router via `router.message.outer_middleware` + `router.callback_query.outer_middleware`; sub-routers inherit.
- Chat filter — on parent router via `router.message.filter(...)` + `router.callback_query.filter(...)`.
- `ContentFilterMiddleware` — NO per-router attachment. One global instance. Features call `content_mw.register(state.state, ContentRule(allowed, error_msg))` for every `waiting_input` / `waiting_manual` state they own. Drift-lock test in `tests/libs/middleware/test_content_filter_drift.py` walks every `StatesGroup` subclass and asserts each `waiting_input` / `waiting_manual` State is registered.
- `PrivateChatFilter` lives in `libs/telegram/filters.py`.
- Access / content-filter text templates — in `libs/templates/` per middleware.
- **Public surface (no `ManagerAccessMiddleware`)** — MUST be gated by an inverse `NotManager` filter at HIGHEST priority, so it never hijacks managers' updates nor shows them "no access". An ungated router that catches `/start` for everyone is a regression.

Skipping any layer = real regression: any Telegram user can send callbacks and reach DB writers if `ManagerAccessMiddleware` is missing.
