# The stdlib bridge, testing log output and version notes

## stdlib Bridge (Third-Party Libraries)

Third-party libs (aiogram, httpx, supabase) use stdlib `logging`. The `ProcessorFormatter` renders their output through the same structlog pipeline.

```python
# In dictConfig — foreign_pre_chain processes stdlib records
"foreign_pre_chain": [
    structlog.stdlib.add_log_level,
    structlog.stdlib.add_logger_name,
    structlog.stdlib.ExtraAdder(),
    timestamper,
]
```

Suppress noisy loggers:
```python
"loggers": {
    "httpx": {"level": "WARNING"},
    "aiogram.event": {"level": "WARNING"},
}
```

## Testing Log Output

See `logging-testing-logs.md` for full patterns. Quick summary:

```python
from structlog.testing import capture_logs

def test_contact_created():
    with capture_logs() as cap_logs:
        service.create_contact(name="test")

    assert cap_logs == [{"event": "contact_created", "contact_id": 1, "log_level": "info"}]
```

**Gotcha:** `capture_logs()` disables all configured processors. Pass specific ones if needed:
```python
with capture_logs(processors=[merge_contextvars]) as cap_logs:
    ...
```

**Gotcha:** `cache_logger_on_first_use=True` makes cached loggers invisible to `capture_logs()`. Disable caching in test configuration.

## Useful Processors Reference

| Processor | Purpose |
|-----------|---------|
| `EventRenamer("msg")` | Rename `event` → `msg` for ELK/Datadog compatibility |
| `CallsiteParameterAdder([FUNC_NAME, LINENO])` | Add callsite info (expensive — place last) |
| `ExceptionRenderer()` | Render exceptions (`format_exc_info` is now an instance of it, not deprecated) |
| `ExceptionDictTransformer(...)` | Serialize exceptions as dicts for JSON output |
| `MaybeTimeStamper()` | Add timestamp only if not already present |
| `make_filtering_bound_logger("info")` | Level filtering without stdlib (accepts string in 25.x) |

## Version Notes (24.x → 25.x)

**Changed in 22.1.0 (not breaking — behavior unchanged):**
- `format_exc_info` → now an instance of `ExceptionRenderer()`, not a function

**New in 25.x:**
- `capture_logs(processors=[...])` — pass processors during testing
- `CallsiteParameter.QUAL_NAME` — qualified name at callsite (Python 3.11+)
- Exception groups support in tracebacks (`Stack.is_group`, `Stack.exceptions`)
- `BoundLogger.bind()` returns `Self` — correct type narrowing
- `make_filtering_bound_logger()` accepts string for `min_level`
- Python 3.13.4 fix: `isEnabledFor()` breaking change handled

## Common Mistakes

| Mistake | Fix |
|---------|-----|
| Renderer as last processor with ProcessorFormatter | Use `wrap_for_formatter` as last; renderer goes in ProcessorFormatter config |
| `merge_contextvars` not first in chain | Move to position 0 — context won't propagate otherwise |
| `structlog.get_logger()` without `__name__` | Always pass `__name__` for logger name in output |
| Logging both AND raising | Choose one: log at handling site, raise everywhere else |
| f-string in log message | Use kwargs: `log.info("event", key=value)` |
| PII in log output | Use only entity IDs, never personal data |
| Wanting a faster logger than `PrintLogger` | Use `WriteLogger` — skips `print()`'s overhead; both classes share the same per-file lock |
| `cache_logger_on_first_use=True` in tests | Disable in test config — cached loggers ignore `capture_logs()` |
