"""Tests for archive flow — S17a 6-button preconfirm + confirmation card.

Tests the 6-button grid builder, enter_archive_flow, the shared
_archive_and_render helper, and the ArchiveReasonCb/ArchiveConfirmCb
callback data budget.
"""

from __future__ import annotations

from datetime import date, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from apps.call_bot.models.contact import Contact
from apps.potential.errors import ArchiveWriteError
from apps.potential.features.potential_pipeline.handlers.archive.archive_flow import (
    ArchiveConfirmAction,
    ArchiveConfirmCb,
    ArchiveFlowSG,
    ArchiveReason,
    ArchiveReasonCb,
    build_preconfirm_keyboard,
    create_archive_flow_router,
    enter_archive_flow,
)
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.enums import CardMode, FinalStatus, TrackStateKind
from apps.potential.models.finale import FinalePreconditions
from apps.potential.models.track_state import (
    CokeState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.services.track_state.finality import FinalState

_TG_ID = 7
_CID = 42
_MSG_ID = 100


def _contact(*, age: int = 28, cesarean: int = 0, children: int = 1) -> Contact:
    return Contact.model_validate(
        {
            "id": _CID,
            "name": "Test",
            "age": age,
            "cesarean_count": cesarean,
            "children_count": children,
            "created_at": datetime(2026, 1, 1),
            "updated_at": datetime(2026, 1, 1),
        }
    )


def _card(
    *,
    mode: CardMode = CardMode.NORMAL,
    age: int = 28,
    cesarean: int = 0,
    children: int = 1,
) -> PotentialCardData:
    final: FinalState | None = None
    if mode in {CardMode.REJECTED, CardMode.IN_PROGRAM}:
        status = (
            FinalStatus.JOINED if mode == CardMode.IN_PROGRAM else FinalStatus.ARCHIVED
        )
        final = FinalState(
            status=status,
            at=date(2026, 4, 25),
            reason_ru="test",
            reason_uz="test",
        )
    return PotentialCardData(
        contact=_contact(age=age, cesarean=cesarean, children=children),
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=final,
        mode=mode,
        finale_preconditions=FinalePreconditions(
            met=False,
            previous_coke_event_id=None,
            previous_analysis_event_id=None,
        ),
    )


@pytest.fixture
def state() -> AsyncMock:
    s = AsyncMock()
    s.clear = AsyncMock()
    s.set_state = AsyncMock()
    s.update_data = AsyncMock()
    s.get_data = AsyncMock(return_value={})
    return s


@pytest.fixture
def callback() -> MagicMock:
    msg = MagicMock(message_id=_MSG_ID, message_thread_id=None)
    user = MagicMock(id=_TG_ID)
    cb = MagicMock(from_user=user, message=msg)
    cb.bot = MagicMock()
    cb.bot.edit_message_text = AsyncMock()
    return cb


# ---- build_preconfirm_keyboard (DL-S17-1, DL-S17-2) --------------------


class TestBuildPreconfirmKeyboard:
    """S17a DL-S17-1: all 6 buttons present regardless of contact data."""

    def test_always_6_buttons(self) -> None:
        kb = build_preconfirm_keyboard(
            has_negative_event=False,
            age_out_of_range=False,
            cesarean_too_many=False,
            no_children=False,
        )
        buttons = [btn for row in kb.inline_keyboard for btn in row]
        assert len(buttons) == 6

    def test_3x2_grid_layout(self) -> None:
        kb = build_preconfirm_keyboard(
            has_negative_event=True,
            age_out_of_range=True,
            cesarean_too_many=True,
            no_children=True,
        )
        assert len(kb.inline_keyboard) == 3
        assert all(len(row) == 2 for row in kb.inline_keyboard)


class TestPreconfirmButtonColors:
    """S17a DL-S17-2: button color matches contact data."""

    def test_ready_blue_when_has_negative_event(self) -> None:
        kb = build_preconfirm_keyboard(
            has_negative_event=True,
            age_out_of_range=False,
            cesarean_too_many=False,
            no_children=False,
        )
        ready_btn = kb.inline_keyboard[0][0]
        assert getattr(ready_btn, "style", None) != "danger"

    def test_ready_red_when_no_negative_event(self) -> None:
        kb = build_preconfirm_keyboard(
            has_negative_event=False,
            age_out_of_range=False,
            cesarean_too_many=False,
            no_children=False,
        )
        ready_btn = kb.inline_keyboard[0][0]
        assert ready_btn.style == "danger"

    def test_age_blue_when_out_of_range(self) -> None:
        kb = build_preconfirm_keyboard(
            has_negative_event=False,
            age_out_of_range=True,
            cesarean_too_many=False,
            no_children=False,
        )
        age_btn = kb.inline_keyboard[1][0]
        assert getattr(age_btn, "style", None) != "danger"

    def test_age_red_when_in_range(self) -> None:
        kb = build_preconfirm_keyboard(
            has_negative_event=False,
            age_out_of_range=False,
            cesarean_too_many=False,
            no_children=False,
        )
        age_btn = kb.inline_keyboard[1][0]
        assert age_btn.style == "danger"

    def test_cesarean_blue_when_too_many(self) -> None:
        kb = build_preconfirm_keyboard(
            has_negative_event=False,
            age_out_of_range=False,
            cesarean_too_many=True,
            no_children=False,
        )
        cesarean_btn = kb.inline_keyboard[1][1]
        assert getattr(cesarean_btn, "style", None) != "danger"

    def test_cesarean_red_when_normal(self) -> None:
        kb = build_preconfirm_keyboard(
            has_negative_event=False,
            age_out_of_range=False,
            cesarean_too_many=False,
            no_children=False,
        )
        cesarean_btn = kb.inline_keyboard[1][1]
        assert cesarean_btn.style == "danger"

    def test_no_children_blue_when_zero(self) -> None:
        kb = build_preconfirm_keyboard(
            has_negative_event=False,
            age_out_of_range=False,
            cesarean_too_many=False,
            no_children=True,
        )
        no_ch_btn = kb.inline_keyboard[2][1]
        assert getattr(no_ch_btn, "style", None) != "danger"

    def test_no_children_red_when_has_children(self) -> None:
        kb = build_preconfirm_keyboard(
            has_negative_event=False,
            age_out_of_range=False,
            cesarean_too_many=False,
            no_children=False,
        )
        no_ch_btn = kb.inline_keyboard[2][1]
        assert no_ch_btn.style == "danger"

    def test_custom_always_blue(self) -> None:
        kb = build_preconfirm_keyboard(
            has_negative_event=False,
            age_out_of_range=False,
            cesarean_too_many=False,
            no_children=False,
        )
        custom_btn = kb.inline_keyboard[0][1]
        assert getattr(custom_btn, "style", None) != "danger"

    def test_back_always_blue(self) -> None:
        kb = build_preconfirm_keyboard(
            has_negative_event=False,
            age_out_of_range=False,
            cesarean_too_many=False,
            no_children=False,
        )
        back_btn = kb.inline_keyboard[2][0]
        assert getattr(back_btn, "style", None) != "danger"


# ---- enter_archive_flow -------------------------------------------------


async def test_enter_archive_flow_sets_state_and_edits_message(
    callback: MagicMock,
    state: AsyncMock,
) -> None:
    card = _card(mode=CardMode.NORMAL, age=17)
    await enter_archive_flow(callback, state, card=card)
    state.update_data.assert_awaited_once()
    kw = state.update_data.await_args.kwargs
    assert kw["contact_id"] == _CID
    assert kw["entry_msg_id"] == _MSG_ID
    assert kw["age_out_of_range"] is True
    state.set_state.assert_awaited_once_with(ArchiveFlowSG.step0_suggestions)
    callback.bot.edit_message_text.assert_awaited_once()


async def test_enter_archive_flow_stores_condition_flags(
    callback: MagicMock,
    state: AsyncMock,
) -> None:
    card = _card(mode=CardMode.NORMAL, age=28, cesarean=2, children=0)
    await enter_archive_flow(callback, state, card=card)
    kw = state.update_data.await_args.kwargs
    assert kw["age_out_of_range"] is False
    assert kw["cesarean_too_many"] is True
    assert kw["no_children_flag"] is True


# ---- router shape + callback_data budget ---------------------------------


def test_router_has_name() -> None:
    router = create_archive_flow_router()
    assert router.name == "archive_flow"


def test_archive_reason_cb_under_64_bytes() -> None:
    cb = ArchiveReasonCb(reason=ArchiveReason.NO_CHILDREN)
    assert len(cb.pack().encode("utf-8")) <= 64


def test_archive_confirm_cb_under_64_bytes() -> None:
    cb = ArchiveConfirmCb(action=ArchiveConfirmAction.YES)
    assert len(cb.pack().encode("utf-8")) <= 64


# ---- _archive_and_render ------------------------------------------------


def _mock_list_fetcher() -> AsyncMock:
    f = AsyncMock()
    page = MagicMock()
    page.page = 1
    page.total_pages = 1
    page.rows = (MagicMock(unseen_lab_msgs=0, unseen_doctor_msgs=0),)
    f.fetch_page = AsyncMock(return_value=page)
    return f


def _mock_session() -> AsyncMock:
    s = AsyncMock()
    s.get_ui_state = AsyncMock(
        return_value={
            "page": 1,
            "filter": None,
            "opened_contact_id": None,
            "search_query": None,
            "sub_filter": None,
            "current_screen": None,
        }
    )
    s.save_ui_state = AsyncMock()
    return s


async def test_archive_and_render_writes_then_renders_list() -> None:
    from apps.potential.features.potential_pipeline.handlers.archive.archive_flow import (  # noqa: E501
        _archive_and_render,
    )

    bot = MagicMock()
    bot.edit_message_text = AsyncMock()
    bot.delete_messages = AsyncMock()
    bot.send_message = AsyncMock(return_value=MagicMock(message_id=54321))
    archiver = AsyncMock()
    archiver.archive_contact = AsyncMock(return_value=999)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card.return_value = _card(mode=CardMode.NORMAL)

    settings = MagicMock()
    settings.call.webapp_url = "https://example.test"
    session = _mock_session()
    await _archive_and_render(
        cb=AsyncMock(),
        callback_answer=MagicMock(),
        bot=bot,
        archiver=archiver,
        card_fetcher=card_fetcher,
        settings=settings,
        session=session,
        list_fetcher=_mock_list_fetcher(),
        main_msg=AsyncMock(),
        telegram_id=_TG_ID,
        contact_id=_CID,
        entry_msg_id=_MSG_ID,
        reason_code="auto_criteria",
        criteria_matched=["age_out_of_range"],
        original_lang="ru",
        normalized_by_llm=False,
        delete_ids=[],
    )

    archiver.archive_contact.assert_awaited_once()
    session.get_ui_state.assert_awaited_once()
    session.save_ui_state.assert_awaited_once()


async def test_archive_and_render_on_write_error_reverts() -> None:
    from apps.potential.features.potential_pipeline.handlers.archive.archive_flow import (  # noqa: E501
        _archive_and_render,
    )

    bot = MagicMock()
    bot.edit_message_text = AsyncMock()
    archiver = AsyncMock()
    archiver.archive_contact = AsyncMock(
        side_effect=ArchiveWriteError("already archived"),
    )
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card.return_value = _card(mode=CardMode.NORMAL)

    settings = MagicMock()
    settings.call.webapp_url = "https://example.test"
    await _archive_and_render(
        cb=AsyncMock(),
        callback_answer=MagicMock(),
        bot=bot,
        archiver=archiver,
        card_fetcher=card_fetcher,
        settings=settings,
        session=AsyncMock(),
        list_fetcher=AsyncMock(),
        main_msg=AsyncMock(),
        telegram_id=_TG_ID,
        contact_id=_CID,
        entry_msg_id=_MSG_ID,
        reason_code="manager_custom",
        criteria_matched=[],
        original_lang="ru",
        normalized_by_llm=False,
        delete_ids=[],
    )
    archiver.archive_contact.assert_awaited_once()
    from apps.potential.features.potential_pipeline.render.main_card import (
        drain_pending_card_renders,
    )

    await drain_pending_card_renders()
    bot.edit_message_text.assert_awaited()


async def test_archive_and_render_post_commit_navigates_to_list() -> None:
    """S25 Bug 9+10: after archive, navigate to list (not fetch card)."""
    from apps.potential.features.potential_pipeline.handlers.archive.archive_flow import (  # noqa: E501
        _archive_and_render,
    )

    bot = MagicMock()
    bot.edit_message_text = AsyncMock()
    bot.delete_messages = AsyncMock()
    bot.send_message = AsyncMock(return_value=MagicMock(message_id=54321))
    archiver = AsyncMock()
    archiver.archive_contact = AsyncMock(return_value=999)
    card_fetcher = AsyncMock()

    settings = MagicMock()
    settings.call.webapp_url = "https://example.test"
    session = _mock_session()
    lf = _mock_list_fetcher()
    await _archive_and_render(
        cb=AsyncMock(),
        callback_answer=MagicMock(),
        bot=bot,
        archiver=archiver,
        card_fetcher=card_fetcher,
        settings=settings,
        session=session,
        list_fetcher=lf,
        main_msg=AsyncMock(),
        telegram_id=_TG_ID,
        contact_id=_CID,
        entry_msg_id=_MSG_ID,
        reason_code="manager_custom",
        criteria_matched=[],
        original_lang="ru",
        normalized_by_llm=False,
        delete_ids=[],
    )
    archiver.archive_contact.assert_awaited_once()
    card_fetcher.fetch_card.assert_not_awaited()
    session.get_ui_state.assert_awaited_once()
    lf.fetch_page.assert_awaited_once()
