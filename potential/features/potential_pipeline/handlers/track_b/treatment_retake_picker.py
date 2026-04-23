"""[🧪 Пересдача] from sub-treatment -- delegates to analyses_picker(is_retake=True)."""

from __future__ import annotations

import structlog
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from dishka.integrations.aiogram import inject

from potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)
from potential.features.potential_pipeline.handlers.track_b.analyses_picker import (
    enter_analyses_picker,
)

logger = structlog.get_logger(__name__)


def create_treatment_retake_router() -> Router:
    parent = Router(name="treatment_retake_picker")

    @parent.callback_query(
        TrackBSub.filter(F.action == TrackBSubAction.TREATMENT_RETAKE),
    )
    @inject
    async def on_retake(
        cb: CallbackQuery,
        state: FSMContext,
    ) -> None:
        assert cb.from_user is not None
        data = await state.get_data()
        contact_id = int(data.get("contact_id", 0))
        if contact_id == 0:
            logger.warning(
                "treatment_retake_no_contact_id",
                telegram_id=cb.from_user.id,
            )
            return
        # The sub-treatment card was rendered from a card with
        # track_b.treatment_event_id; we read it from FSM if it was stashed,
        # otherwise the picker accepts None (the saved retake event will
        # still mark is_retake=True without a previous_treatment_event_id
        # link -- spec says the link is optional analytics metadata).
        prev_treatment_id_raw = data.get("previous_treatment_event_id")
        prev_treatment_id = (
            int(prev_treatment_id_raw) if prev_treatment_id_raw is not None else None
        )
        await enter_analyses_picker(
            cb,
            state,
            contact_id,
            True,
            prev_treatment_id,
        )

    return parent


__all__ = ["create_treatment_retake_router"]
