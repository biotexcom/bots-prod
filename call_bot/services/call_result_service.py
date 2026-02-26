"""Call result service -- records call outcomes."""

import structlog

from call_bot.services.protocols import ContactWriter
from call_bot.services.results import CallResult

logger = structlog.get_logger(__name__)


class CallResultService:
    """Records the outcome of a manager's call to a contact."""

    __slots__ = ("_writer",)

    def __init__(self, writer: ContactWriter) -> None:
        self._writer = writer

    async def record(self, *, contact_id: int, reached: bool) -> CallResult:
        """Record whether the contact was reached.

        Raises ContactNotFoundError if contact doesn't exist.
        """
        status = "called" if reached else "not_reached"
        contact = await self._writer.update(contact_id, {"status": status})
        logger.info("call_result_recorded", contact_id=contact.id, status=status)
        return CallResult(contact_id=contact.id, status=status)
