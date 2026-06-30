"""build_card_content appends the archive block at the bottom when present."""

from datetime import UTC, datetime

from apps.call_bot.features.trainee.render_card import build_card_content
from apps.call_bot.models.archive_history import ArchiveHistory
from apps.call_bot.models.call_state import ContactState
from apps.call_bot.models.card_data import CardData
from apps.call_bot.models.contact import Contact


def _contact() -> Contact:
    now = datetime(2026, 5, 30, tzinfo=UTC)
    return Contact.model_validate(
        {"id": 1, "name": "A", "created_at": now, "updated_at": now}
    )


def test_archive_block_appended() -> None:
    data = CardData(
        contact=_contact(),
        call_state=ContactState(),
        msg_id=10,
        phones=[],
        archive=ArchiveHistory(
            reason="wrong_gender",
            archived_at=datetime(2026, 5, 28, tzinfo=UTC),
            count=1,
        ),
    )
    text, _kb = build_card_content(data)
    assert "архиве" in text


def test_no_archive_no_block() -> None:
    data = CardData(contact=_contact(), call_state=ContactState(), msg_id=10, phones=[])
    text, _kb = build_card_content(data)
    assert "архиве" not in text
