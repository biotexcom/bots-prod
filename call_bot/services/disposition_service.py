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
from libs.telegram.protocols import PotentialTopicEnsurer
from potential.errors import TopicCreationError

logger = structlog.get_logger(__name__)

# Disposition -> target status mapping (only 3 special cases, rest -> CALLED)
_DISPOSITION_TO_STATUS: dict[Disposition, ContactStatus] = {
    Disposition.WANTS_PROGRAM: ContactStatus.HOT,
    Disposition.THINKING: ContactStatus.WARM,
    Disposition.BLOCKED: ContactStatus.BLOCKED,
}

# Dispositions that put the contact into the "⭐ Потенциальные" pipeline (S1b).
# Module-level frozenset to avoid re-creating on every call (python-performance §7).
_PIPELINE_DISPOSITIONS: frozenset[Disposition] = frozenset(
    {
        Disposition.WANTS_PROGRAM,
        Disposition.THINKING,
        Disposition.MANUALLY_ADDED,
    }
)


class DispositionService:
    """Applies trainee's disposition choice after a call."""

    __slots__ = ("_potential_topic", "_repo")

    def __init__(
        self,
        repo: ContactDispositionWriter,
        potential_topic: PotentialTopicEnsurer,
    ) -> None:
        self._repo = repo
        self._potential_topic = potential_topic

    async def apply_disposition(
        self,
        contact_id: int,
        disposition: str,
        telegram_id: int,
        unitalk_state: str,
        seconds_talk: int,
        cause: int | None,
    ) -> None:
        """Apply disposition: trash, set status, or update streak.

        For pipeline dispositions (wants_program/thinking/manually_added),
        also ensures the '⭐ Потенциальные' topic exists. Topic creation failure
        is logged as warning — disposition is already persisted, topic can be
        created later on the next trainee action.
        """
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

        # 2. Apply business logic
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

        # 3. Phase S1b: ensure '⭐ Потенциальные' topic for pipeline dispositions.
        if disp in _PIPELINE_DISPOSITIONS:
            try:
                await self._potential_topic.ensure_potential_topic(telegram_id)
            except TopicCreationError as exc:
                logger.warning(
                    "topic_create_deferred",
                    telegram_id=telegram_id,
                    contact_id=contact_id,
                    error=str(exc),
                )
