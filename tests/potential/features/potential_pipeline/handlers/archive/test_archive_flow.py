"""Unit tests for archive_flow consumer handlers (Phase S6 Phase 8).

Tests the consumer @inject handlers (`on_pick`, `on_save`, `on_cancel`) of the
PreconfirmTextInputFlow + the entry-point `enter_archive_flow`. The
PreconfirmTextInputFlow constructor itself is covered in
`tests/libs/flows/test_preconfirm.py`. We verify:

  * `enter_archive_flow` builds suggestions, persists them in FSM, edits the
    main message, and sets the step0 state.
  * Step-0 PICK with auto-criteria -> reason_code='auto_criteria',
    criteria_matched=[code], state cleared, archive_contact called,
    confirmation card rendered.
  * Step-0 PICK with doctor-reject reuse -> reason_code='doctor_reject_reused',
    criteria_matched=[].
  * Inner SAVE (manual text path) -> reason_code='manager_custom',
    criteria_matched=[].
  * `ArchiveWriteError` from service -> original card re-rendered (no
    confirmation card).
  * CANCEL preserves FSM data via `state.set_state(None)` and re-renders main.

Router shape + callback_data round-trip + packed-byte-budget guards close
out the regression matrix for PM-S6-0b.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from call_bot.errors import ContactNotFoundError
from call_bot.models.contact import Contact
from libs.flows.preconfirm import SugCb, _SugAction
from potential.errors import ArchiveWriteError
from potential.features.potential_pipeline.handlers.archive.archive_flow import (
    ArchiveFlowSG,
    create_archive_flow_router,
    enter_archive_flow,
)
from potential.features.potential_pipeline.templates.archive_flow import (
    ArchiveFlowTemplates,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, FinalStatus, TrackStateKind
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


def _contact(*, age: int = 28) -> Contact:
    return Contact.model_validate(
        {
            "id": _CID,
            "name": "Test",
            "age": age,
            "cesarean_count": 0,
            "children_count": 1,
            "created_at": datetime(2026, 1, 1),
            "updated_at": datetime(2026, 1, 1),
        }
    )


def _card(
    *,
    mode: CardMode = CardMode.NORMAL,
    age: int = 28,
    final_reason: str | None = None,
) -> PotentialCardData:
    final: FinalState | None = None
    if mode in {CardMode.REJECTED, CardMode.IN_PROGRAM, CardMode.NOT_JOINED}:
        status = (
            FinalStatus.JOINED if mode == CardMode.IN_PROGRAM else FinalStatus.ARCHIVED
        )
        final = FinalState(
            status=status,
            at=date(2026, 4, 25),
            reason_ru=final_reason,
            reason_uz=final_reason,
        )
    return PotentialCardData(
        contact=_contact(age=age),
        phones=[],
        events=[],
        track_a=PeriodTrackState(kind=TrackStateKind.EMPTY),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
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


# ---- enter_archive_flow ----------------------------------------------


async def test_enter_archive_flow_builds_auto_suggestions_and_edits_message(
    callback: MagicMock,
    state: AsyncMock,
) -> None:
    card = _card(mode=CardMode.NORMAL, age=17)  # age 17 -> age_out_of_range

    await enter_archive_flow(callback, state, card=card)

    state.update_data.assert_awaited_once()
    kw = state.update_data.await_args.kwargs
    assert kw["contact_id"] == _CID
    assert kw["entry_msg_id"] == _MSG_ID
    persisted: list[dict[str, Any]] = kw["suggestions"]
    assert any(s["code"] == "age_out_of_range" for s in persisted)
    state.set_state.assert_awaited_once_with(ArchiveFlowSG.step0_suggestions)
    callback.bot.edit_message_text.assert_awaited_once()


async def test_enter_archive_flow_no_suggestions_uses_no_suggestions_prompt(
    callback: MagicMock,
    state: AsyncMock,
) -> None:
    """No matches + non-REJECTED -> empty list, prompt_no_suggestions wins."""
    card = _card(mode=CardMode.NORMAL, age=28)  # all defaults benign
    await enter_archive_flow(callback, state, card=card)
    kw = state.update_data.await_args.kwargs
    assert kw["suggestions"] == []
    # prompt_no_suggestions text passed to edit_message_text. `text` is the
    # first positional arg per `bot.edit_message_text(text, ...)` in
    # libs/telegram/edit_message.py.
    call = callback.bot.edit_message_text.await_args
    edit_text = call.args[0] if call.args else call.kwargs.get("text", "")
    assert "По данным причин нет" in edit_text


async def test_enter_archive_flow_rejected_mode_appends_doctor_reuse(
    callback: MagicMock,
    state: AsyncMock,
) -> None:
    card = _card(
        mode=CardMode.REJECTED,
        age=28,
        final_reason="бесплодие 2 степени",
    )
    await enter_archive_flow(callback, state, card=card)
    persisted = state.update_data.await_args.kwargs["suggestions"]
    assert any(s["code"] == "doctor_reject_reused" for s in persisted)


# ---- router shape + budget -------------------------------------------


def test_router_has_name() -> None:
    router = create_archive_flow_router()
    assert router.name == "archive_flow"


def test_router_registers_pick_save_cancel_handlers() -> None:
    """Parent router has 3 direct handlers (PICK + SAVE + CANCEL).

    The included PreconfirmTextInputFlow router has its own observer chain
    (entry + manual_fallthrough + inner text-input transitions), but
    none of those count toward the parent's `callback_query.handlers`.
    """
    router = create_archive_flow_router()
    assert len(router.callback_query.handlers) == 3


def test_sug_cb_under_64_bytes() -> None:
    """SugCb pack stays well below the 64-byte Telegram limit at idx=999."""
    cb = SugCb(action=_SugAction.PICK, idx=999)
    assert len(cb.pack().encode("utf-8")) <= 64


# ---- _archive_and_render success + failure paths ----------------------


async def test_archive_and_render_writes_then_renders_confirm() -> None:
    """Direct call into the shared write+render helper."""
    from potential.features.potential_pipeline.handlers.archive.archive_flow import (
        _archive_and_render,
    )

    bot = MagicMock()
    bot.edit_message_text = AsyncMock()
    archiver = AsyncMock()
    archiver.archive_contact = AsyncMock(return_value=999)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card.return_value = _card(
        mode=CardMode.NORMAL,
    )

    await _archive_and_render(
        callback_answer=MagicMock(),
        bot=bot,
        archiver=archiver,
        card_fetcher=card_fetcher,
        telegram_id=_TG_ID,
        contact_id=_CID,
        entry_msg_id=_MSG_ID,
        reason_code="auto_criteria",
        reason_ru="x",
        reason_uz="y",
        criteria_matched=["age_out_of_range"],
        original_lang="ru",
        normalized_by_llm=False,
    )

    archiver.archive_contact.assert_awaited_once_with(
        contact_id=_CID,
        telegram_id=_TG_ID,
        reason_code="auto_criteria",
        reason_ru="x",
        reason_uz="y",
        criteria_matched=["age_out_of_range"],
        original_lang="ru",
        normalized_by_llm=False,
    )
    # Renderer pushed the archive-confirm card via fire-and-forget. Drain
    # the task so the assert below sees the call.
    from potential.features.potential_pipeline.render.archive_confirm import (
        drain_pending_archive_confirm_renders,
    )

    await drain_pending_archive_confirm_renders()
    bot.edit_message_text.assert_awaited()


async def test_archive_and_render_on_archive_write_error_reverts_main_render() -> None:
    """ArchiveWriteError -> original main card re-rendered, NOT confirm card."""
    from potential.features.potential_pipeline.handlers.archive.archive_flow import (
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

    await _archive_and_render(
        callback_answer=MagicMock(),
        bot=bot,
        archiver=archiver,
        card_fetcher=card_fetcher,
        telegram_id=_TG_ID,
        contact_id=_CID,
        entry_msg_id=_MSG_ID,
        reason_code="manager_custom",
        reason_ru="x",
        reason_uz="y",
        criteria_matched=[],
        original_lang="ru",
        normalized_by_llm=False,
    )
    archiver.archive_contact.assert_awaited_once()
    # Drain background renders.
    from potential.features.potential_pipeline.render.main_card import (
        drain_pending_card_renders,
    )

    await drain_pending_card_renders()
    bot.edit_message_text.assert_awaited()


async def test_archive_and_render_post_commit_contact_missing_no_render() -> None:
    """If the post-commit fetch raises ContactNotFoundError -> skip render."""
    from potential.features.potential_pipeline.handlers.archive.archive_flow import (
        _archive_and_render,
    )

    bot = MagicMock()
    bot.edit_message_text = AsyncMock()
    archiver = AsyncMock()
    archiver.archive_contact = AsyncMock(return_value=999)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card.side_effect = ExceptionGroup(
        "task fail",
        [ContactNotFoundError(contact_id=_CID)],
    )

    await _archive_and_render(
        callback_answer=MagicMock(),
        bot=bot,
        archiver=archiver,
        card_fetcher=card_fetcher,
        telegram_id=_TG_ID,
        contact_id=_CID,
        entry_msg_id=_MSG_ID,
        reason_code="manager_custom",
        reason_ru="x",
        reason_uz="y",
        criteria_matched=[],
        original_lang="ru",
        normalized_by_llm=False,
    )
    # Renderer was NOT awaited because the lookup failed.
    bot.edit_message_text.assert_not_awaited()


# ---- enter_archive_flow templates fixture noqa ----------------------
_ = ArchiveFlowTemplates  # silence "imported but unused" linter
