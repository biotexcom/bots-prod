"""build_card_content derives готово/итог from Redis call_state, never the DB."""

from datetime import UTC, datetime

from aiogram.types import InlineKeyboardMarkup

from apps.call_bot.features.trainee.render_card import build_card_content
from apps.call_bot.features.trainee.templates import DispositionTemplates
from apps.call_bot.models.call_state import ContactState
from apps.call_bot.models.card_data import CardData
from apps.call_bot.models.contact import Contact
from apps.call_bot.models.enums import CallResult, Disposition


def _contact(disposition: str | None = None) -> Contact:
    now = datetime.now(UTC)
    return Contact.model_validate(
        {"id": 1, "created_at": now, "updated_at": now, "disposition": disposition},
    )


def _has_disposition_buttons(kb: InlineKeyboardMarkup) -> bool:
    # obzvon-1: itog buttons now ASK for confirm (action="disp_ask") before apply.
    return any(
        btn.callback_data is not None and "disp_ask" in btn.callback_data
        for row in kb.inline_keyboard
        for btn in row
    )


class TestCardReadsRedisNotDb:
    def test_recall_clears_redis_itog_reopens_disposition_buttons(self) -> None:
        """Deadlock fix: DB still holds the old итог, but a re-call cleared the
        Redis итог. The card MUST show disposition buttons again (reads Redis)."""
        data = CardData(
            contact=_contact(disposition=Disposition.NO_ANSWER.value),  # stale DB итог
            call_state=ContactState(result=CallResult.NOANSWER, cause=16),  # Redis None
            msg_id=10,
        )
        _text, kb = build_card_content(data)
        assert _has_disposition_buttons(kb)

    def test_redis_itog_set_shows_done_even_if_db_has_none(self) -> None:
        """Redis holds the итог → готово view (selected + back, no buttons);
        the DB value is irrelevant to the render."""
        data = CardData(
            contact=_contact(disposition=None),  # DB empty
            call_state=ContactState(
                result=CallResult.ANSWER,
                seconds_talk=30,
                cause=16,
                disposition=Disposition.WANTS_PROGRAM.value,  # Redis итог
            ),
            msg_id=10,
        )
        text, kb = build_card_content(data)
        assert not _has_disposition_buttons(kb)
        assert DispositionTemplates.selected_text(Disposition.WANTS_PROGRAM) in text
