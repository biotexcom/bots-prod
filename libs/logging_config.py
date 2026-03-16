"""structlog configuration — shared across all bots."""

import logging
import sys

import structlog

_DEFAULT_NOISY: tuple[str, ...] = ("httpx", "aiogram.event", "hpack")


def setup_logging(
    *,
    json_logs: bool,
    noisy_loggers: tuple[str, ...] = _DEFAULT_NOISY,
) -> None:
    """Configure structlog and suppress noisy stdlib loggers.

    Args:
        json_logs: True for JSON output (production), False for console (dev).
        noisy_loggers: Logger names to set to WARNING level.
    """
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

    structlog.configure(
        processors=[*shared_processors, renderer],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(file=sys.stderr),
        cache_logger_on_first_use=True,
    )

    for name in noisy_loggers:
        logging.getLogger(name).setLevel(logging.WARNING)
