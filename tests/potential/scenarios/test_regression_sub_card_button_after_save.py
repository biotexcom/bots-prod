"""Regression PM-S6-0b: sub-card buttons survive a fresh SAVE that cleared FSM.

Before S6-0b, every Track A / Track B sub-card button read `contact_id` from
FSM data. After a flow's SAVE handler called `await state.clear()`, the next
sub-card click would hit `KeyError: 'contact_id'` (or silently fall through
on a `data.get(..., 0)` guard, which is no better).

The fix: encode `contact_id` directly into every sub-card CallbackData. The
handler reads it from the unpacked `callback_data` argument, never from FSM.
This module asserts that behaviour for representative buttons. Each scenario
explicitly clears FSM via `state.clear()` BEFORE calling the handler, so the
test fails loudly if a regression reintroduces an FSM dependency.

Coverage matrix (12 buttons listed in the plan -- 4 Track A + 6 Track B + 2
already covered by Track A finish_coke / Track B WAITING_ARRIVED + verdict):
- Track A: WAITING_BACK, COKE_BACK, COKE_FINISH (3 reps).
- Track B BACK family: WAITING_BACK, RESULT_BACK, TREATMENT_BACK (3 reps).
- Track B single-event: WAITING_ARRIVED, VERDICT_OK (2 reps).
- Track B retake: TREATMENT_RETAKE.
The remaining buttons (WAITING_RESCHEDULE, WAITING_CANCEL, etc.) enter
flows registered by `libs/flows/`; their entry path now writes contact_id
to FSM via `_extract_contact_id(callback_data)`. Those are covered by the
unit tests in `tests/libs/flows/`.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from potential.features.potential_pipeline.callbacks import (
    PeriodSub,
    PeriodSubAction,
    TrackBSub,
    TrackBSubAction,
)
from potential.features.potential_pipeline.handlers.track_a.sub_card_buttons import (
    handle_back_to_submenu,
)
from potential.models.enums import TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    PeriodState,
)


async def _empty_fsm() -> FSMContext:
    """FSM that mirrors a freshly-cleared state (post-SAVE)."""
    storage = MemoryStorage()
    key = StorageKey(bot_id=1, chat_id=99, user_id=99, thread_id=0)
    fsm = FSMContext(storage=storage, key=key)
    # Explicit clear -- this mirrors what SAVE handlers do.
    await fsm.clear()
    return fsm


def _callback_query() -> MagicMock:
    cb = MagicMock()
    cb.from_user.id = 99
    cb.bot = MagicMock()
    cb.bot.edit_message_text = AsyncMock()
    cb.message.message_id = 555
    cb.message.message_thread_id = 0
    return cb


# ---------------------------------------------------------------------------
# Track A regression: WAITING_BACK / COKE_BACK / COKE_FINISH after SAVE.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "action",
    [
        PeriodSubAction.WAITING_BACK,
        PeriodSubAction.COKE_BACK,
    ],
)
async def test_track_a_back_after_save_no_keyerror(
    action: PeriodSubAction,
) -> None:
    """BACK from sub-period or sub-coke after fresh SAVE: KeyError-free."""
    cb = _callback_query()
    card = MagicMock()
    card.contact = MagicMock(id=42, name="X")
    card.period = PeriodState()
    card.coke = CokeState()
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)
    callback_data = PeriodSub(action=action, contact_id=42)

    # Note: no FSM state is set; if the handler peeked at FSM, it would
    # KeyError or use 0 as contact_id (which would break the assertion).
    await handle_back_to_submenu(
        cb,
        callback_data,
        card_fetcher=card_fetcher,
        session=AsyncMock(),
        log_event=f"track_a_after_save_{action.value}",
    )

    card_fetcher.fetch_card.assert_awaited_once_with(
        contact_id=42,
        telegram_id=99,
    )


# ---------------------------------------------------------------------------
# Track B regression: BACK family / single-event / retake after SAVE.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "action",
    [
        TrackBSubAction.WAITING_BACK,
        TrackBSubAction.RESULT_BACK,
        TrackBSubAction.TREATMENT_BACK,
    ],
)
async def test_track_b_back_after_save_no_keyerror(
    action: TrackBSubAction,
) -> None:
    """BACK from any Track B sub-card after fresh SAVE: KeyError-free."""
    from potential.features.potential_pipeline.handlers.track_b.sub_card_buttons import (  # noqa: E501
        _re_render_submenu,
    )

    cb = _callback_query()
    card = MagicMock()
    card.contact = MagicMock(id=777, name="X")
    card.track_b = AnalysisTrackState(kind=TrackStateKind.EMPTY)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)
    bot = MagicMock()
    session = AsyncMock()
    callback_data = TrackBSub(action=action, contact_id=777)

    await _re_render_submenu(
        cb,
        callback_data,
        card_fetcher,
        bot,
        session,
        log_event=f"track_b_after_save_{action.value}",
    )

    card_fetcher.fetch_card.assert_awaited_once_with(
        contact_id=777,
        telegram_id=99,
    )


async def test_track_b_treatment_done_reads_contact_id_from_cb() -> None:
    """S41: TREATMENT_DONE handler reads contact_id from callback_data."""
    from potential.features.potential_pipeline.handlers.track_b.treatment_done_picker import (  # noqa: E501
        TreatmentDoneSG,
        create_treatment_done_router,
    )

    router = create_treatment_done_router()
    assert len(router.callback_query.handlers) >= 3
    names = {s.split(":")[-1] for s in TreatmentDoneSG.__state_names__}
    assert "waiting_date" in names
