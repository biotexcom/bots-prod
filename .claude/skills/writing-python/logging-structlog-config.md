# structlog Configuration Recipes

## Contents

- [Production Configuration (JSON output via ProcessorFormatter)](#production-configuration-json-output-via-processorformatter)
- [Dev Console Configuration (Standalone, no ProcessorFormatter)](#dev-console-configuration-standalone-no-processorformatter)
- [Quick Start (one-liner)](#quick-start-one-liner)
- [Performance Notes](#performance-notes)
- [EventRenamer](#eventrenamer)
- [CallsiteParameterAdder](#callsiteparameteradder)
- [ExceptionDictTransformer (JSON exceptions)](#exceptiondicttransformer-json-exceptions)

## Production Configuration (JSON output via ProcessorFormatter)

```python
import logging
import logging.config
import sys
import structlog


def configure_logging(debug: bool = False) -> None:
    """Call once at startup. Drives both structlog and stdlib logging."""
    timestamper = structlog.processors.TimeStamper(fmt="iso")
    is_dev = debug or sys.stderr.isatty()

    # Processors for stdlib records (third-party libraries)
    foreign_pre_chain: list[structlog.types.Processor] = [
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.ExtraAdder(),
        timestamper,
    ]

    # Final renderer depends on environment
    renderer: structlog.types.Processor = (
        structlog.dev.ConsoleRenderer(colors=True)
        if is_dev
        else structlog.processors.JSONRenderer()
    )

    logging.config.dictConfig({
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "structured": {
                "()": structlog.stdlib.ProcessorFormatter,
                "processors": [
                    structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                    renderer,
                ],
                "foreign_pre_chain": foreign_pre_chain,
            },
        },
        "handlers": {
            "default": {
                "class": "logging.StreamHandler",
                "formatter": "structured",
                "stream": "ext://sys.stderr",
            },
        },
        "loggers": {
            "": {"handlers": ["default"], "level": "DEBUG" if debug else "INFO"},
            "httpx": {"level": "WARNING"},
            "aiogram.event": {"level": "WARNING"},
            "hpack": {"level": "WARNING"},
        },
    })

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,          # MUST be first
            structlog.stdlib.filter_by_level,                 # early: skip expensive ops
            structlog.stdlib.add_log_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.PositionalArgumentsFormatter(),
            timestamper,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.ExceptionRenderer(),         # replaces format_exc_info
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,  # MUST be last
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
```

## Dev Console Configuration (Standalone, no ProcessorFormatter)

Simpler setup for scripts or quick debugging — no stdlib integration:

```python
def configure_dev_logging() -> None:
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_log_level,
            structlog.processors.TimeStamper(fmt="%H:%M:%S"),
            structlog.dev.set_exc_info,
            structlog.dev.ConsoleRenderer(colors=True),
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=False,  # False for dev — allows reconfigure
    )
```

## Quick Start (one-liner)

For scripts where you just want stdlib integration without manual config:

```python
structlog.stdlib.recreate_defaults()
```

This sets up ProcessorFormatter on stdlib logging and optionally configures logging itself.

## Performance Notes

### Processor ordering
Place `filter_by_level` early in the chain — it checks the log level and drops events before expensive processors (TimeStamper, StackInfoRenderer, ExceptionRenderer) run. For high-throughput services this avoids unnecessary work on DEBUG/INFO events filtered at WARNING level.

If using `CallsiteParameterAdder`, place it last before the renderer — it inspects the call stack, which is comparatively expensive; the official docs advise requesting only the callsite parameters you actually need.

### WriteLogger vs PrintLogger
When structlog and stdlib logging write to the same stream (stdout/stderr):
- **WriteLogger** — `file.write(log + "\n")` + flush, wrapped in the same per-file `threading.Lock` that PrintLogger uses (`_get_lock_for_file()` in structlog `_output.py`)
- **PrintLogger** — a single `print(log, file=f, flush=True)` call, wrapped in the identical per-file `threading.Lock`; thread-safe since v0.4.2 (2014)

`WriteLogger` is "a little faster" per the official docs (it skips `print()`'s overhead), but both classes rely on identical locking — neither is a lock-free/atomic alternative, neither interleaves output in concurrent code, and both are safe to use in production.

### Logger caching
`cache_logger_on_first_use=True` caches the configured logger after the first log call. Small performance boost by avoiding repeated wrapper setup. But cached loggers ignore later config changes — set to `False` in tests and dev.

## EventRenamer

Some log aggregators (ELK, Datadog, Grafana Loki) expect the message field to be named `msg` or `message` rather than structlog's default `event`:

```python
structlog.processors.EventRenamer(to="msg")
```

Add to the processor chain before the renderer. If you also need a custom `event` key for something else, use the `replace_by` parameter:

```python
structlog.processors.EventRenamer(to="msg", replace_by="_event")
# {"event": "my_data", "msg": "original event name"}
```

## CallsiteParameterAdder

Adds source location info to log events. Useful for debugging but has performance cost:

```python
structlog.processors.CallsiteParameterAdder(
    parameters=[
        structlog.processors.CallsiteParameter.FUNC_NAME,
        structlog.processors.CallsiteParameter.LINENO,
        structlog.processors.CallsiteParameter.MODULE,
        # Python 3.11+ only, structlog-native events only:
        structlog.processors.CallsiteParameter.QUAL_NAME,
    ]
)
```

Available parameters: `FILENAME`, `FUNC_NAME`, `LINENO`, `MODULE`, `PATHNAME`, `PROCESS`, `PROCESS_NAME`, `THREAD`, `THREAD_NAME`, `QUAL_NAME` (3.11+), `QUAL_MODULE` (26.1.0+).

Place last in the chain (before renderer) — it inspects the call stack.

## ExceptionDictTransformer (JSON exceptions)

For JSON output, serialize exceptions as structured dicts instead of text:

```python
structlog.processors.ExceptionRenderer(
    exception_formatter=structlog.tracebacks.ExceptionDictTransformer(
        locals_max_length=10,        # truncate local variable repr
        locals_hide_sunder=True,     # hide _private vars
        locals_hide_dunder=True,     # hide __dunder__ vars
    )
)
```

This makes stack traces machine-readable — log aggregators can query by exception type, message, or frame.
