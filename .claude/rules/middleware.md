# Middleware (aiogram)
For patterns (outer/inner, ContextVar, error handling): `~/.claude/skills/python-layered-architecture/references/middleware-patterns.md`
## CRITICAL
1. **Two placement levels** — parent router middleware = access gate (runs on ALL updates); sub-router middleware = scoped logic (only updates reaching that sub-router). Parent MW inherits to children automatically
2. **Specify update types explicitly** — `router.message.outer_middleware(mw)` + `router.callback_query.outer_middleware(mw)` separately. Don't assume one covers both
3. **BaseMiddleware for cross-cutting** — access control, logging context, error handling. `BaseFilter` for per-handler conditions (role checks, chat type). Middleware = always runs; Filter = opt-in per handler
4. **Outer MW runs BEFORE router filters** — aiogram order: outer middleware → router filters → handler filters → handler. If middleware does DB/API calls, duplicate critical router filters (e.g. `chat.type`) as early return in middleware to avoid wasted requests
## HIGH
4. **Access gate pattern** — middleware on parent router checks permissions (DB/cache), injects user data into `data["key"]`. Denied CallbackQuery → `callback.answer(text, show_alert=True)`. Denied Message → reply + `schedule_delete()` (or ignore in private chat)
5. **Content filter pattern** — middleware on sub-router (message only, NOT callback_query) blocks unwanted messages. Command handlers on earlier sub-router catch valid commands first (sub-router order matters — see `handlers.md` #11)
6. **TTLCache for BOTH denied AND allowed users** — `_denied: TTLCache(maxsize=10_000, ttl=86400)` for denied IDs. `_allowed: TTLCache[int, Manager](maxsize=1_000, ttl=60)` for active users. Both Message and CallbackQuery use `_check_access()` with the same denied→allowed→DB check path. Without positive cache, every button click from an active trainee = DB query + Dishka container creation. 60s TTL = balance between freshness (deactivation takes effect in ≤60s) and performance (30 clicks/min → 1 DB query instead of 30)
7. **DI in middleware** — resolve from Dishka container: `container = data["dishka_container"]; service = await container.get(Protocol)`. Never store request-scoped deps on middleware instance
## MEDIUM
8. **Middleware ordering** — outer middleware runs BEFORE handler, wraps inner. Multiple middleware on same router: registration order = execution order (first registered = outermost). Put error handling outermost, logging next, access checks innermost
9. **Context propagation** — `bind_contextvars()` in logging middleware; automatically available in all downstream code via `merge_contextvars` in structlog chain. No manual passing needed
10. **`schedule_delete()` for cleanup** — `common/schedule_delete.py` shared utility. `asyncio.create_task()` with `asyncio.sleep(delay)` then `message.delete()`. Used in access denials and content filter replies. Always fire-and-forget with error suppression (message may already be deleted)
11. **LangMiddleware** — `libs/middleware/dispatcher/lang.py`, registered via `get_global_middleware()` on `dp.update.outer_middleware()`. Parameterized: `supported: frozenset[str]` (default `{"uz"}`), `default: str` (default `"ru"`). Reads `data["event_from_user"].language_code`, sets `_lang_var` ContextVar from `libs.i18n`. Runs innermost (closest to handler)
12. **Middleware location** — dispatcher middleware (error, logging, lang) in `libs/middleware/dispatcher/`. Feature middleware (topic_access, manager_access) in `libs/middleware/feature/`. Dialog middleware (content_filter) in `libs/middleware/dialog/`. `get_global_middleware()` in `libs/middleware/__init__.py`
13. **TelegramErrorMiddleware** — `libs/middleware/dispatcher/error_handler.py`. No constructor args. Catches unhandled exceptions → `logger.exception()` (Sentry captures via LoggingIntegration). Swallows for user — no crash visible
14. **ThrottleMiddleware** — `libs/middleware/dispatcher/throttle.py`, registered on `dp.callback_query.middleware()` in `create_dp()`. In-memory TTLCache(1s, maxsize=10_000), blocks duplicate callback_query per (user_id, callback_data). Key set on entry, removed in `finally` after handler completes. No Redis, ~50ns per check
15. **CallbackAnswerMiddleware** — `aiogram.utils.callback_answer.CallbackAnswerMiddleware(pre=True)`, registered on `dp.callback_query.middleware()` BEFORE ThrottleMiddleware in `create_dp()`. Auto-answers all callback queries instantly. Handlers needing dynamic text use `@flags.callback_answer(pre=False)` + `callback_answer: CallbackAnswer` parameter — middleware answers after handler with `callback_answer.text`
16. **events_isolation (Phase S1b)** — `Dispatcher(..., events_isolation=storage.create_isolation())` in `create_dp()`. Prevents parallel handlers for the same FSM key `(bot_id, chat_id, user_id, thread_id)`: second click waits for first handler to complete (up to 60s default). Critical for S3+ LLM flows and multi-step transactions. Tests using `MemoryStorage` fall back to `SimpleEventIsolation()` — `create_dp()` resolves via `getattr(storage, "create_isolation", None)`
17. **RedisStorage 7-day TTL (Phase S1b)** — `call_bot/providers/storage.py` sets `state_ttl=timedelta(days=7)` and `data_ttl=timedelta(days=7)`. Safety net for abandoned FSM flows (architecture §6.10 rule 2) — handlers still MUST call `state.clear()` on all terminal paths, this TTL only catches the forgotten edge cases
18. **TopicFilter (deferred to S2+)** — `libs/telegram/filters.py::TopicFilter(reader)` exists and is unit-tested, but not yet wired into `call_bot/features/trainee/__init__.py` or `potential/features/potential_pipeline/__init__.py`. Requires passing a `RedisTraineeSession` / `RedisPotentialSession` bound method as reader, which needs container access in `setup()` — wire this in S2 when the feature-discovery chain is extended to accept the container
19. **Feature router security checklist (MANDATORY)** — every top-level feature router registered via `auto_discover()` MUST install the correct stack or it's a security/UX regression.

| Surface | Access middleware | Chat filter | Topic filter | Content filter |
|---|---|---|---|---|
| Private DM, no topics (call_bot/trainee) | `ManagerAccessMiddleware` (role check) | `PrivateChatFilter` | — | `ContentFilterMiddleware` on sub-routers with message handlers |
| Private DM with topics (potential_pipeline, Bot API 9.3+) | `ManagerAccessMiddleware` (role check) | `PrivateChatFilter` | `TopicFilter(reader=session.get_thread_id)` | `ContentFilterMiddleware` with per-state rules for FSM waiting_* |
| Supergroup forum topic (call_bot/topic, visa_bot/topic) | `TopicAccessMiddleware` (chat+thread+role) | — | already covered by `TopicAccessMiddleware` | `ContentFilterMiddleware` if any waiting_* |

Rules:
- `ManagerAccessMiddleware` — ONCE on parent router via `router.message.outer_middleware` + `router.callback_query.outer_middleware`; all sub-routers inherit.
- Chat/topic filters — on parent router via `router.message.filter(...)` + `router.callback_query.filter(...)` (multiple `.filter()` calls AND together).
- `ContentFilterMiddleware` — NOT on parent; attach ONLY to sub-routers that accept messages. Leave start/onboarding without it so commands pass through. For sub-routers with FSM waiting_input / waiting_manual states, pass `rules={state.state: ContentRule(frozenset({"text"}), send_text)}`; otherwise `default_msg=use_menu_buttons` blocks all messages.
- `PrivateChatFilter` and `TopicFilter` live in `libs/telegram/filters.py` (shared across features).
- Access / filter / content-filter text templates — in `libs/templates/` per middleware (see `.claude/rules/templates.md §12`).

Skipping any layer = real regression (any Telegram user can send callbacks and reach DB writers if `ManagerAccessMiddleware` is missing; events leak across topics if `TopicFilter` is missing).
