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
        callback_data: TrackBSub,
        state: FSMContext,
    ) -> None:
        assert cb.from_user is not None
        # PM-S6-0b: contact_id comes from callback_data (FSM may be cleared
        # by a prior SAVE flow on the same card). previous_treatment_event_id
        # is still pulled from FSM when present (optional analytics link).
        contact_id = callback_data.contact_id
        data = await state.get_data()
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
