"""Error handler for topic feature."""

import structlog
from aiogram.types import ErrorEvent

from call_bot.errors import ImportValidationError
from call_bot.features.topic.templates import TopicTemplates

logger = structlog.get_logger(__name__)


async def topic_error_handler(event: ErrorEvent) -> bool:
    """Handle topic-specific errors with user-friendly messages."""
    if isinstance(event.exception, ImportValidationError):
        logger.warning(
            "topic_import_validation_error",
            error=event.exception.message,
        )
        if event.update.message is not None:
            await event.update.message.answer(
                TopicTemplates.import_error(event.exception.message),
            )
        return True
    return False
