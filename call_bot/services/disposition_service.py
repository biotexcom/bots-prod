"""Disposition service — business logic for contact disposition after calls."""

import structlog

from call_bot.models.enums import (
    ANSWER_DISPOSITIONS,
    STREAK_DISPOSITIONS,
    TRASH_DISPOSITIONS,
    ContactStatus,
    Disposition,
)
from call_bot.repositories.protocols import ContactDispositionWriter

logger = structlog.get_logger(__name__)

# Disposition -> target status mapping (only 3 special cases, rest -> CALLED)
_DISPOSITION_TO_STATUS: dict[Disposition, ContactStatus] = {
    Disposition.WANTS_PROGRAM: ContactStatus.HOT,
    Disposition.THINKING: ContactStatus.WARM,
    Disposition.BLOCKED: ContactStatus.BLOCKED,
}


class DispositionService:
    """Applies trainee's disposition choice after a call."""

    __slots__ = ("_repo",)

    def __init__(self, repo: ContactDispositionWriter) -> None:
        self._repo = repo

    async def apply_disposition(
        self,
        contact_id: int,
        disposition: str,
        telegram_id: int,
        unitalk_state: str,
        seconds_talk: int,
        cause: int | None,
    ) -> None:
        """Apply disposition: trash, set status, or update streak."""
        disp = Disposition(disposition)

        # 1. Log disposition selected (always)
        logger.info(
            "disposition_selected",
            contact_id=contact_id,
            telegram_id=telegram_id,
            disposition=disposition,
            unitalk_state=unitalk_state,
            unitalk_cause=cause,
            seconds_talk=seconds_talk,
        )

        # 2. Mismatch detection
        is_answer_result = unitalk_state == "ANSWER"
        is_answer_disposition = disp in ANSWER_DISPOSITIONS
        if is_answer_result != is_answer_disposition:
            logger.error(
                "disposition_mismatch",
                contact_id=contact_id,
                telegram_id=telegram_id,
                unitalk_state=unitalk_state,
                unitalk_cause=cause,
                trainee_disposition=disposition,
                seconds_talk=seconds_talk,
            )

        # 3. Apply business logic
        if disp in TRASH_DISPOSITIONS:
            await self._repo.move_to_trash(
                contact_id,
                trash_reason=disposition,
                trashed_by=telegram_id,
            )
            return

        status = _DISPOSITION_TO_STATUS.get(disp, ContactStatus.CALLED)
        increment = disp in STREAK_DISPOSITIONS
        reset = disp in ANSWER_DISPOSITIONS

        await self._repo.apply_disposition(
            contact_id,
            status=status.value,
            disposition=disposition,
            disposition_by=telegram_id,
            increment_streak=increment,
            reset_streak=reset,
        )
