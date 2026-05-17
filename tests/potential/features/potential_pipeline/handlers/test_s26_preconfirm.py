"""Tests for S26 preconfirm/confirmation UX improvements.

Covers:
  * Preconfirm text includes neg event line when neg event exists.
  * Preconfirm text does NOT include neg event line when no neg event.
  * Confirmation text uses <blockquote expandable> not quotes.
  * Confirmation text includes neg event line for reason_code=negative_event.
  * Confirmation text does NOT include neg event line for reason_code=manager_custom.
"""

from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from potential.features.potential_pipeline.handlers.archive.archive_flow import (
    enter_archive_flow,
)
from potential.features.potential_pipeline.handlers.callback.return_flow import (
    enter_return_flow,
)
from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType

_TG_ID = 7
_CID = 42
_MSG_ID = 100


def _neg_event(
    *,
    eid: int = 1,
    event_type: EventType = EventType.DIF_SKIPPED,
    short_ru: str = "Передумала в последний момент",
    short_uz: str = "Oxirgi daqiqada fikr o'zgardi",
) -> CandidateEvent:
    return CandidateEvent.model_validate(
        {
            "id": eid,
            "contact_id": _CID,
            "event_type": event_type,
            "payload": {
                "short_ru": short_ru,
                "short_uz": short_uz,
                "full_ru": short_ru,
                "full_uz": short_uz,
            },
            "created_at": datetime(2026, 5, 1, 10, 0, 0),
            "created_by": _TG_ID,
        }
    )


def _card_mock(events: list[CandidateEvent]) -> MagicMock:
    return MagicMock(
        contact=MagicMock(
            id=_CID,
            age=28,
            cesarean_count=0,
            children_count=1,
        ),
        events=events,
        phones=[],
        period=MagicMock(),
        coke=MagicMock(),
        track_b=MagicMock(),
        track_c=MagicMock(),
        track_d=MagicMock(),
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


# ---- return_flow preconfirm ------------------------------------------------


class TestReturnFlowPreconfirmNegEventLine:
    async def test_preconfirm_contains_neg_event_line_when_event_exists(
        self,
        callback: MagicMock,
        state: AsyncMock,
    ) -> None:
        ev = _neg_event(short_ru="Передумала", short_uz="Boshqa fikr")
        captured: list[str] = []

        async def _fake_edit(
            bot: object, *, chat_id: int, message_id: int, text: str, **kw: object
        ) -> None:
            captured.append(text)

        with (
            patch(
                "potential.features.potential_pipeline.handlers.callback."
                "return_flow._build_header",
                return_value="<b>Заголовок</b>",
            ),
            patch(
                "potential.features.potential_pipeline.handlers.callback."
                "return_flow.edit_message",
                side_effect=_fake_edit,
            ),
        ):
            await enter_return_flow(callback, state, card=_card_mock([ev]))

        assert len(captured) == 1
        text = captured[0]
        # neg event line should appear (contains DIF_SKIPPED icon 💉)
        assert "💉" in text
        # "Передумала" short text from event should be present
        assert "Передумала" in text

    async def test_preconfirm_no_neg_line_when_no_event(
        self,
        callback: MagicMock,
        state: AsyncMock,
    ) -> None:
        captured: list[str] = []

        async def _fake_edit(
            bot: object, *, chat_id: int, message_id: int, text: str, **kw: object
        ) -> None:
            captured.append(text)

        with (
            patch(
                "potential.features.potential_pipeline.handlers.callback."
                "return_flow._build_header",
                return_value="<b>Заголовок</b>",
            ),
            patch(
                "potential.features.potential_pipeline.handlers.callback."
                "return_flow.edit_message",
                side_effect=_fake_edit,
            ),
        ):
            await enter_return_flow(callback, state, card=_card_mock([]))

        assert len(captured) == 1
        text = captured[0]
        # no neg event line; should NOT contain typical event icons
        assert "💉" not in text

    async def test_preconfirm_text_contains_prompt(
        self,
        callback: MagicMock,
        state: AsyncMock,
    ) -> None:
        captured: list[str] = []

        async def _fake_edit(
            bot: object, *, chat_id: int, message_id: int, text: str, **kw: object
        ) -> None:
            captured.append(text)

        with (
            patch(
                "potential.features.potential_pipeline.handlers.callback."
                "return_flow._build_header",
                return_value="<b>Заголовок</b>",
            ),
            patch(
                "potential.features.potential_pipeline.handlers.callback."
                "return_flow.edit_message",
                side_effect=_fake_edit,
            ),
        ):
            await enter_return_flow(callback, state, card=_card_mock([]))

        text = captured[0]
        # header present
        assert "<b>Заголовок</b>" in text


# ---- archive_flow preconfirm -----------------------------------------------


class TestArchiveFlowPreconfirmNegEventLine:
    async def test_preconfirm_contains_neg_event_line_when_event_exists(
        self,
        callback: MagicMock,
        state: AsyncMock,
    ) -> None:
        ev = _neg_event(short_ru="Отменила укол", short_uz="Ukol bekor qilindi")
        captured: list[str] = []

        async def _fake_edit(
            bot: object, *, chat_id: int, message_id: int, text: str, **kw: object
        ) -> None:
            captured.append(text)

        with (
            patch(
                "potential.features.potential_pipeline.handlers.archive."
                "archive_flow._build_header",
                return_value="<b>Заголовок</b>",
            ),
            patch(
                "potential.features.potential_pipeline.handlers.archive."
                "archive_flow.edit_message",
                side_effect=_fake_edit,
            ),
        ):
            await enter_archive_flow(callback, state, card=_card_mock([ev]))

        assert len(captured) == 1
        text = captured[0]
        # DIF_SKIPPED renders 💉
        assert "💉" in text
        assert "Отменила укол" in text

    async def test_preconfirm_no_neg_line_when_no_event(
        self,
        callback: MagicMock,
        state: AsyncMock,
    ) -> None:
        captured: list[str] = []

        async def _fake_edit(
            bot: object, *, chat_id: int, message_id: int, text: str, **kw: object
        ) -> None:
            captured.append(text)

        with (
            patch(
                "potential.features.potential_pipeline.handlers.archive."
                "archive_flow._build_header",
                return_value="<b>Заголовок</b>",
            ),
            patch(
                "potential.features.potential_pipeline.handlers.archive."
                "archive_flow.edit_message",
                side_effect=_fake_edit,
            ),
        ):
            await enter_archive_flow(callback, state, card=_card_mock([]))

        text = captured[0]
        assert "💉" not in text


# ---- confirmation: blockquote -------------------------------------------


class TestConfirmationBlockquote:
    async def test_return_confirmation_uses_blockquote_not_quotes(self) -> None:
        from potential.features.potential_pipeline.handlers.callback.return_flow import (
            _show_confirmation,
        )

        state = AsyncMock()
        state.update_data = AsyncMock()
        state.set_state = AsyncMock()
        bot = MagicMock()
        card_mock = _card_mock([_neg_event()])
        card_fetcher = AsyncMock()
        card_fetcher.fetch_card = AsyncMock(return_value=card_mock)
        captured: list[str] = []

        async def _fake_edit(
            bot: object, *, chat_id: int, message_id: int, text: str, **kw: object
        ) -> None:
            captured.append(text)

        with (
            patch(
                "potential.features.potential_pipeline.handlers.callback."
                "return_flow._build_header",
                return_value="<b>Заголовок</b>",
            ),
            patch(
                "potential.features.potential_pipeline.handlers.callback."
                "return_flow.edit_message",
                side_effect=_fake_edit,
            ),
        ):
            await _show_confirmation(
                state,
                bot,
                card_fetcher,
                contact_id=_CID,
                telegram_id=_TG_ID,
                entry_msg_id=_MSG_ID,
                reason_code="negative_event",
                short_ru="Передумала",
                short_uz="Boshqa fikr",
                full_ru="Передумала в последний момент",
                full_uz="Oxirgi daqiqada fikr o'zgardi",
                normalized_by_llm=False,
            )

        text = captured[0]
        assert "<blockquote expandable>" in text
        # old-style plain quotes should NOT appear around the reason
        assert '"Передумала' not in text

    async def test_return_confirmation_negative_event_includes_neg_line(self) -> None:
        from potential.features.potential_pipeline.handlers.callback.return_flow import (
            _show_confirmation,
        )

        state = AsyncMock()
        state.update_data = AsyncMock()
        state.set_state = AsyncMock()
        bot = MagicMock()
        ev = _neg_event(short_ru="Передумала")
        card_mock = _card_mock([ev])
        card_fetcher = AsyncMock()
        card_fetcher.fetch_card = AsyncMock(return_value=card_mock)
        captured: list[str] = []

        async def _fake_edit(
            bot: object, *, chat_id: int, message_id: int, text: str, **kw: object
        ) -> None:
            captured.append(text)

        with (
            patch(
                "potential.features.potential_pipeline.handlers.callback."
                "return_flow._build_header",
                return_value="<b>Заголовок</b>",
            ),
            patch(
                "potential.features.potential_pipeline.handlers.callback."
                "return_flow.edit_message",
                side_effect=_fake_edit,
            ),
        ):
            await _show_confirmation(
                state,
                bot,
                card_fetcher,
                contact_id=_CID,
                telegram_id=_TG_ID,
                entry_msg_id=_MSG_ID,
                reason_code="negative_event",
                short_ru="Передумала",
                short_uz="Boshqa fikr",
                full_ru="Передумала в последний момент",
                full_uz="Oxirgi daqiqada fikr o'zgardi",
                normalized_by_llm=False,
            )

        text = captured[0]
        # DIF_SKIPPED icon present (neg event line rendered)
        assert "💉" in text

    async def test_return_confirmation_manager_custom_no_neg_line(self) -> None:
        from potential.features.potential_pipeline.handlers.callback.return_flow import (
            _show_confirmation,
        )

        state = AsyncMock()
        state.update_data = AsyncMock()
        state.set_state = AsyncMock()
        bot = MagicMock()
        ev = _neg_event(short_ru="Передумала")
        card_mock = _card_mock([ev])
        card_fetcher = AsyncMock()
        card_fetcher.fetch_card = AsyncMock(return_value=card_mock)
        captured: list[str] = []

        async def _fake_edit(
            bot: object, *, chat_id: int, message_id: int, text: str, **kw: object
        ) -> None:
            captured.append(text)

        with (
            patch(
                "potential.features.potential_pipeline.handlers.callback."
                "return_flow._build_header",
                return_value="<b>Заголовок</b>",
            ),
            patch(
                "potential.features.potential_pipeline.handlers.callback."
                "return_flow.edit_message",
                side_effect=_fake_edit,
            ),
        ):
            await _show_confirmation(
                state,
                bot,
                card_fetcher,
                contact_id=_CID,
                telegram_id=_TG_ID,
                entry_msg_id=_MSG_ID,
                reason_code="manager_custom",
                short_ru="Свой текст",
                short_uz="O'z matni",
                full_ru="Свой полный текст",
                full_uz="O'z to'liq matni",
                normalized_by_llm=True,
            )

        text = captured[0]
        assert "<blockquote expandable>" in text
        # manager_custom does NOT include neg event line
        assert "💉" not in text

    async def test_archive_confirmation_uses_blockquote_not_quotes(self) -> None:
        from potential.features.potential_pipeline.handlers.archive.archive_flow import (
            _show_confirmation,
        )

        state = AsyncMock()
        state.update_data = AsyncMock()
        state.set_state = AsyncMock()
        bot = MagicMock()
        ev = _neg_event(short_ru="Отменила укол")
        card_mock = _card_mock([ev])
        card_fetcher = AsyncMock()
        card_fetcher.fetch_card = AsyncMock(return_value=card_mock)
        captured: list[str] = []

        async def _fake_edit(
            bot: object, *, chat_id: int, message_id: int, text: str, **kw: object
        ) -> None:
            captured.append(text)

        with (
            patch(
                "potential.features.potential_pipeline.handlers.archive."
                "archive_flow._build_header",
                return_value="<b>Заголовок</b>",
            ),
            patch(
                "potential.features.potential_pipeline.handlers.archive."
                "archive_flow.edit_message",
                side_effect=_fake_edit,
            ),
        ):
            await _show_confirmation(
                state,
                bot,
                card_fetcher,
                contact_id=_CID,
                telegram_id=_TG_ID,
                entry_msg_id=_MSG_ID,
                reason_code="negative_event",
                short_ru="Отменила укол",
                short_uz="Ukol bekor",
                full_ru="Отменила укол в последний момент",
                full_uz="Ukol oxirgi daqiqada bekor qilindi",
                criteria_matched=[],
                normalized_by_llm=False,
            )

        text = captured[0]
        assert "<blockquote expandable>" in text
        assert '"Отменила' not in text
