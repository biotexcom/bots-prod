"""structlog configuration — shared across all bots."""

import logging
import logging.config
import sys
from typing import Literal

import structlog

_DEFAULT_NOISY: tuple[str, ...] = ("httpx", "aiogram.event", "hpack")

# aiogram.dispatcher logs "Failed to fetch updates" as ERROR on transient
# network errors (Connection reset by peer). aiogram reconnects automatically,
# so these are noise. CRITICAL suppresses both ERROR and WARNING from it.
_SILENCED: tuple[str, ...] = ("aiogram.dispatcher",)


type _ModuleTag = Literal["obzvon", "potential", "assistant", "ad_telegram", "doctor"]


def _module_for(name: str) -> _ModuleTag | None:
    """Map a logger's dotted name to its business-facing surface, or ``None``.

    ``call_bot`` / ``potential`` / ``qa`` match on the top-level package
    prefix; ``claude`` matches as a *substring* so the shared
    ``libs.*.claude_*`` services (process manager, streaming) also tag as
    ``assistant``. A name matching nothing (plain ``libs.*``, third-party)
    returns ``None`` → no ``module`` field. New top-level project = add a
    branch here (see ``.claude/rules/logging.md`` §1).

    The leading ``apps.`` package prefix (projects live under ``apps/``) is
    stripped first so the prefix checks below stay keyed on the bare project
    name — keeping the surface mapping unchanged across the apps/ move.
    """
    name = name.removeprefix("apps.")
    if name.startswith("call_bot"):
        return "obzvon"
    if name.startswith("potential"):
        return "potential"
    if name.startswith("doctor"):
        return "doctor"
    if name.startswith("ad_telegram"):
        return "ad_telegram"
    if name.startswith("qa") or "claude" in name:
        return "assistant"
    return None


def _add_module(
    logger: object,
    method_name: str,
    event_dict: structlog.types.EventDict,
) -> structlog.types.EventDict:
    """Tag each log line with the project it originated from (`module` field).

    Reads the stdlib ``LogRecord`` name, which is present only after
    ``wrap_for_formatter`` bridges structlog → stdlib — i.e. only inside
    ``ProcessorFormatter.processors`` (the ``_record`` field is absent in
    ``shared_processors``). A record-less event (the processor reused outside
    ``ProcessorFormatter``) is returned untouched.
    """
    record = event_dict.get("_record")
    if record is None:
        return event_dict
    module = _module_for(record.name)
    if module is not None:
        event_dict["module"] = module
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
