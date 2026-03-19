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
6. **TTLCache for denied users** — `cachetools.TTLCache(maxsize=10_000, ttl=86400)` on middleware instance. Cache denied IDs to avoid repeated DB lookups. Active users always go to DB (short path, important to be fresh)
7. **DI in middleware** — resolve from Dishka container: `container = data["dishka_container"]; service = await container.get(Protocol)`. Never store request-scoped deps on middleware instance
## MEDIUM
8. **Middleware ordering** — outer middleware runs BEFORE handler, wraps inner. Multiple middleware on same router: registration order = execution order (first registered = outermost). Put error handling outermost, logging next, access checks innermost
9. **Context propagation** — `bind_contextvars()` in logging middleware; automatically available in all downstream code via `merge_contextvars` in structlog chain. No manual passing needed
10. **`schedule_delete()` for cleanup** — `common/schedule_delete.py` shared utility. `asyncio.create_task()` with `asyncio.sleep(delay)` then `message.delete()`. Used in access denials and content filter replies. Always fire-and-forget with error suppression (message may already be deleted)
11. **LangMiddleware** — `libs/middleware/dispatcher/lang.py`, registered via `get_global_middleware(notify)` on `dp.update.outer_middleware()`. Parameterized: `supported: frozenset[str]` (default `{"uz"}`), `default: str` (default `"ru"`). Reads `data["event_from_user"].language_code`, sets `_lang_var` ContextVar from `libs.i18n`. Runs innermost (closest to handler)
12. **Middleware location** — dispatcher middleware (error, logging, lang) in `libs/middleware/dispatcher/`. Feature middleware (topic_access, manager_access) in `libs/middleware/feature/`. Dialog middleware (content_filter) in `libs/middleware/dialog/`. `get_global_middleware(notify)` in `libs/middleware/__init__.py` accepts `NotifyCallback` for error notification
13. **TelegramErrorMiddleware callback** — `TelegramErrorMiddleware(notify: NotifyCallback)` in `libs/middleware/dispatcher/error_handler.py`. `NotifyCallback = Callable[[Bot, Exception, int | None], Awaitable[None]]`. Callback created in `main.py` as closure over `settings`. No Dishka resolution in middleware
