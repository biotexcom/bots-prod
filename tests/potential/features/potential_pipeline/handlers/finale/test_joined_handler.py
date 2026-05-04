"""Unit tests for joined_handler (Phase S6 Phase 6 -- Ветка A).

These exercise `handle_finale_joined` directly with AsyncMocks (no Dishka
container, no aiogram dispatch). Scenarios:

  * Met preconditions (full flow): event written -> Mode 4 main card rendered.
  * `FinalePreconditionsNotMet` raised by service: popup shown, NO render.
  * `FinaleWriteError` raised by service: retry popup shown, NO render.
  * Stale-keyboard: card.finale_preconditions.met=False at handler entry ->
    popup, no service call.
  * `ContactNotFoundError` from `card_fetcher.fetch_card` (TaskGroup wrap):
    contact_not_found popup, no service call.

Router shape + callback_data round-trip mirror the not_joined_flow style.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.exceptions import TelegramBadRequest

from call_bot.errors import ContactNotFoundError
from call_bot.models.contact import Contact
from potential.errors import FinalePreconditionsNotMet, FinaleWriteError
from potential.features.potential_pipeline.callbacks import (
    FinalSub,
    FinalSubAction,
)
from potential.features.potential_pipeline.handlers.finale.joined_handler import (
    create_finale_joined_router,
    handle_finale_joined,
)
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, TrackStateKind
from potential.models.finale import FinalePreconditions
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)
from potential.services.track_state.finality import FinalState

_TG_ID = 7
_CID = 42
_MSG_ID = 100


def _contact() -> Contact:
    return Contact.model_validate(
        {
            "id": _CID,
            "name": "Test Girl",
            "city": "Ташкент",
            "age": 25,
            "height": 170,
            "weight": 60,
            "children_count": 1,
            "cesarean_count": 0,
            "blood_type": "II+",
            "status": "hot",
            "assigned_to": _TG_ID,
            "assigned_at": datetime(2026, 1, 1),
            "disposition": "wants_program",
            "disposition_at": datetime(2026, 1, 1),
            "disposition_by": _TG_ID,
            "noanswer_streak": 0,
            "created_at": datetime(2026, 1, 1),
            "updated_at": datetime(2026, 1, 1),
            "last_call_status": None,
            "last_call_cause": None,
        },
    )


def _card(*, mode: CardMode, met: bool) -> PotentialCardData:
    pre = FinalePreconditions(
        met=met,
        previous_coke_event_id=10 if met else None,
        previous_analysis_event_id=20 if met else None,
    )
    final: FinalState | None = None
    if mode == CardMode.IN_PROGRAM:
        final = FinalState(
            status=__import__(
                "potential.models.enums",
                fromlist=["FinalStatus"],
            ).FinalStatus.JOINED,
            at=date(2026, 4, 25),
            reason_ru=None,
            reason_uz=None,
        )
    return PotentialCardData(
        contact=_contact(),
        phones=[],
        events=[],
        track_a=PeriodTrackState(kind=TrackStateKind.EMPTY),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=final,
        mode=mode,
        finale_preconditions=pre,
    )


@pytest.fixture
def state() -> AsyncMock:
    s = AsyncMock()
    s.clear = AsyncMock()
    return s


@pytest.fixture
def callback_answer() -> MagicMock:
    return MagicMock()


@pytest.fixture
def cb() -> MagicMock:
    msg = MagicMock(message_id=_MSG_ID)
    user = MagicMock(id=_TG_ID)
    cb = MagicMock(from_user=user, message=msg)
    return cb


@pytest.fixture
def settings() -> MagicMock:
    s = MagicMock()
    s.call.webapp_url = "https://example.test/webapp"
    return s


@pytest.fixture
def bot() -> MagicMock:
    b = MagicMock()
    # `render_main_card` calls bot.edit_message_text via libs.telegram.edit_message
    b.edit_message_text = AsyncMock()
    return b


@pytest.fixture
def card_fetcher() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def service() -> AsyncMock:
    s = AsyncMock()
    s.mark_joined_program = AsyncMock(return_value=999)
    return s


@pytest.fixture
def cb_data() -> FinalSub:
    return FinalSub(action=FinalSubAction.JOINED, contact_id=_CID)


@pytest.fixture
def session() -> AsyncMock:
    """RedisPotentialSession stub — UI state on entry, save on exit."""
    s = AsyncMock()
    s.get_ui_state = AsyncMock(
        return_value={"page": 2, "filter": None, "opened_contact_id": _CID},
    )
    s.save_ui_state = AsyncMock()
    return s


@pytest.fixture
def list_fetcher() -> AsyncMock:
    """ListPageFetcher stub returning a minimal ListPageData."""
    from potential.models.list_page import ListPageData

    f = AsyncMock()
    f.fetch_page = AsyncMock(
        return_value=ListPageData(
            rows=(),
            page=2,
            total_pages=2,
            total=0,
            total_unfiltered=0,
            filter=None,
            counts={},
            prev_neighbour_row=None,
            next_neighbour_row=None,
        ),
    )
    return f


# ---- happy path --------------------------------------------------------


async def test_met_preconditions_writes_and_navigates_to_list(
    cb: MagicMock,
    cb_data: FinalSub,
    callback_answer: MagicMock,
    state: AsyncMock,
    service: AsyncMock,
    card_fetcher: AsyncMock,
    bot: MagicMock,
    settings: MagicMock,
    session: AsyncMock,
    list_fetcher: AsyncMock,
) -> None:
    """S14 Task 5.3 — after `mark_joined_program` succeeds, navigate to the
    list page (contact filtered out by `status='in_program'`) + bilingual
    success popup. The Mode 4 IN_PROGRAM banner re-render is gone.
    """
    # Single fetch (precondition check); no post-write fetch (list takes over).
    card_fetcher.fetch_card.return_value = _card(mode=CardMode.NORMAL, met=True)

    await handle_finale_joined(
        cb,
        cb_data,
        callback_answer,
        state,
        service=service,
        card_fetcher=card_fetcher,
        bot=bot,
        settings=settings,
        session=session,
        list_fetcher=list_fetcher,
    )
    state.clear.assert_awaited_once()
    service.mark_joined_program.assert_awaited_once_with(
        contact_id=_CID,
        telegram_id=_TG_ID,
        previous_coke_event_id=10,
        previous_analysis_event_id=20,
    )
    # NEW: list page fetched + UI state cleared (opened_contact_id=None).
    session.get_ui_state.assert_awaited_once_with(_TG_ID)
    list_fetcher.fetch_page.assert_awaited_once()
    save_kwargs = session.save_ui_state.await_args.kwargs
    assert save_kwargs["opened_contact_id"] is None
    # Bilingual success popup.
    assert callback_answer.text == MainCardTemplates.popup_joined_program_recorded()
    # Card render path no longer fires.
    card_fetcher.fetch_card.assert_awaited_once()  # precondition fetch only


# ---- service raises FinalePreconditionsNotMet --------------------------


async def test_stale_keyboard_shows_already_done_popup_no_render(
    cb: MagicMock,
    cb_data: FinalSub,
    callback_answer: MagicMock,
    state: AsyncMock,
    service: AsyncMock,
    card_fetcher: AsyncMock,
    bot: MagicMock,
    settings: MagicMock,
    session: AsyncMock,
    list_fetcher: AsyncMock,
) -> None:
    card_fetcher.fetch_card.return_value = _card(mode=CardMode.NORMAL, met=True)
    service.mark_joined_program.side_effect = FinalePreconditionsNotMet("stale")

    await handle_finale_joined(
        cb,
        cb_data,
        callback_answer,
        state,
        service=service,
        card_fetcher=card_fetcher,
        bot=bot,
        settings=settings,
        session=session,
        list_fetcher=list_fetcher,
    )
    assert callback_answer.text == MainCardTemplates.popup_finale_already_done()
    bot.edit_message_text.assert_not_awaited()


# ---- service raises FinaleWriteError -----------------------------------


async def test_infra_error_shows_retry_popup_no_render(
    cb: MagicMock,
    cb_data: FinalSub,
    callback_answer: MagicMock,
    state: AsyncMock,
    service: AsyncMock,
    card_fetcher: AsyncMock,
    bot: MagicMock,
    settings: MagicMock,
    session: AsyncMock,
    list_fetcher: AsyncMock,
) -> None:
    card_fetcher.fetch_card.return_value = _card(mode=CardMode.NORMAL, met=True)
    service.mark_joined_program.side_effect = FinaleWriteError("db down")

    await handle_finale_joined(
        cb,
        cb_data,
        callback_answer,
        state,
        service=service,
        card_fetcher=card_fetcher,
        bot=bot,
        settings=settings,
        session=session,
        list_fetcher=list_fetcher,
    )
    assert callback_answer.text == MainCardTemplates.popup_save_failed_retry()
    bot.edit_message_text.assert_not_awaited()


# ---- defensive: card.finale_preconditions.met=False at handler entry ----


async def test_preconditions_met_false_short_circuits(
    cb: MagicMock,
    cb_data: FinalSub,
    callback_answer: MagicMock,
    state: AsyncMock,
    service: AsyncMock,
    card_fetcher: AsyncMock,
    bot: MagicMock,
    settings: MagicMock,
    session: AsyncMock,
    list_fetcher: AsyncMock,
) -> None:
    """The dispatcher should have blocked this, but defend anyway."""
    card_fetcher.fetch_card.return_value = _card(mode=CardMode.NORMAL, met=False)

    await handle_finale_joined(
        cb,
        cb_data,
        callback_answer,
        state,
        service=service,
        card_fetcher=card_fetcher,
        bot=bot,
        settings=settings,
        session=session,
        list_fetcher=list_fetcher,
    )
    assert (
        callback_answer.text == MainCardTemplates.popup_finale_preconditions_not_met()
    )
    service.mark_joined_program.assert_not_awaited()
    bot.edit_message_text.assert_not_awaited()


# ---- ContactNotFoundError from fetch ----------------------------------


async def test_contact_not_found_during_fetch_short_circuits(
    cb: MagicMock,
    cb_data: FinalSub,
    callback_answer: MagicMock,
    state: AsyncMock,
    service: AsyncMock,
    card_fetcher: AsyncMock,
    bot: MagicMock,
    settings: MagicMock,
    session: AsyncMock,
    list_fetcher: AsyncMock,
) -> None:
    """`fetch_card` raises ContactNotFoundError inside a TaskGroup -> popup."""
    card_fetcher.fetch_card.side_effect = ExceptionGroup(
        "task group fail",
        [ContactNotFoundError(contact_id=_CID)],
    )

    await handle_finale_joined(
        cb,
        cb_data,
        callback_answer,
        state,
        service=service,
        card_fetcher=card_fetcher,
        bot=bot,
        settings=settings,
        session=session,
        list_fetcher=list_fetcher,
    )
    assert callback_answer.text == MainCardTemplates.popup_contact_not_found()
    service.mark_joined_program.assert_not_awaited()


# ---- router shape + callback_data ------------------------------------


def test_router_has_name() -> None:
    router = create_finale_joined_router()
    assert router.name == "potential_pipeline_finale_joined"


def test_router_registers_one_callback_handler() -> None:
    router = create_finale_joined_router()
    assert len(router.callback_query.handlers) == 1


def test_callback_data_round_trip() -> None:
    cb = FinalSub(action=FinalSubAction.JOINED, contact_id=_CID)
    packed = cb.pack()
    unpacked = FinalSub.unpack(packed)
    assert unpacked.action == FinalSubAction.JOINED
    assert unpacked.contact_id == _CID


def test_packed_callback_under_64_bytes() -> None:
    cb = FinalSub(action=FinalSubAction.JOINED, contact_id=9223372036854775807)
    assert len(cb.pack().encode("utf-8")) <= 64


# ---- noqa unused imports ---------------------------------------------
_ = (TelegramBadRequest, Any)  # silence import-checks
