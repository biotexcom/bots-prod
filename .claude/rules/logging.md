# Logging (structlog)
Before configuring or writing log statements, read the skill:
- `~/.claude/skills/structured-logging/SKILL.md` and relevant `references/`
## CRITICAL
1. **`structlog.get_logger(__name__)`** — always pass `__name__`; never bare `structlog.get_logger()`
2. **contextvars for request context** — `bind_contextvars()` in middleware; `merge_contextvars` first in processor chain
3. **Log OR raise, not both** — log at the handling site; raise everywhere else; duplicates pollute logs
## HIGH
4. **No PII in logs** — use only `contact_id`, `user_id`, `deal_id`; never names, phones, emails
5. **JSON in production** — `ProcessorFormatter` with `JSONRenderer()`; `ConsoleRenderer` in dev only
6. **Log at boundaries** — service entry/exit, external call results, state transitions; not inside tight loops
7. **Structured kwargs** — `log.info("event_name", key=value)` not f-strings; snake_case event names
## MEDIUM
8. **`log.exception()` for unexpected errors** — includes full traceback automatically
9. **`ExceptionRenderer()`** — replaces deprecated `format_exc_info` in structlog 24.x+
10. **Suppress noisy loggers** — `httpx`, `aiogram.event`, `hpack` set to WARNING in dictConfig
