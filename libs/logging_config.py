"""structlog configuration — shared across all bots."""

import logging
import logging.config
import sys

import structlog

_DEFAULT_NOISY: tuple[str, ...] = ("httpx", "aiogram.event", "hpack")

# aiogram.dispatcher logs "Failed to fetch updates" as ERROR on transient
# network errors (Connection reset by peer). aiogram reconnects automatically,
# so these are noise. CRITICAL suppresses both ERROR and WARNING from it.
_SILENCED: tuple[str, ...] = ("aiogram.dispatcher",)


def _add_module(
    logger: object,
    method_name: str,
    event_dict: structlog.types.EventDict,
) -> structlog.types.EventDict:
    """Tag each log line with the project it originated from (`module` field).

    Reads the stdlib ``LogRecord`` name, which is present only after
    ``wrap_for_formatter`` bridges structlog → stdlib — i.e. only inside
    ``ProcessorFormatter.processors`` (the ``_record`` field is absent in
    ``shared_processors``). Maps the top-level package to a business-facing
    surface name. Loggers matching no surface (``libs.*``, third-party) get
    no ``module`` field.
    """
    record = event_dict.get("_record")
    name: str = record.name if record is not None else ""
    if name.startswith("call_bot"):
        event_dict["module"] = "obzvon"
    elif name.startswith("potential"):
        event_dict["module"] = "potential"
    elif name.startswith("qa") or "claude" in name:
        event_dict["module"] = "assistant"
    return event_dict


def setup_logging(
    *,
    json_logs: bool,
    noisy_loggers: tuple[str, ...] = _DEFAULT_NOISY,
) -> None:
    """Configure structlog over stdlib logging.

    structlog → stdlib logging → handlers (stderr + TelegramErrorHandler).
    This ensures any handler on root logger (e.g. TelegramErrorHandler)
    receives all structlog events.

    Args:
        json_logs: True for JSON output (production), False for console (dev).
        noisy_loggers: Logger names to set to WARNING level.
    """
    # Processors shared between structlog and stdlib formatter
    shared_processors: list[structlog.types.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.ExceptionRenderer(),
    ]

    if json_logs:
        renderer: structlog.types.Processor = structlog.processors.JSONRenderer()
    else:
        renderer = structlog.dev.ConsoleRenderer()

    # Configure stdlib logging with ProcessorFormatter
    formatter = structlog.stdlib.ProcessorFormatter(
        processors=[
            _add_module,
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            renderer,
        ],
        foreign_pre_chain=shared_processors,
    )

    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(formatter)

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(logging.INFO)

    # Configure structlog to route through stdlib logging
    structlog.configure(
        processors=[
            *shared_processors,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    for name in noisy_loggers:
        logging.getLogger(name).setLevel(logging.WARNING)
    for name in _SILENCED:
        logging.getLogger(name).setLevel(logging.CRITICAL)
