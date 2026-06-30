"""Frozen dataclass for card display data — returned by TraineeCardService."""

from dataclasses import dataclass, field

from apps.call_bot.models.archive_history import ArchiveHistory
from apps.call_bot.models.call_state import ContactState
from apps.call_bot.models.contact import Contact
from apps.call_bot.models.contact_phone import ContactPhone


@dataclass(frozen=True, slots=True)
class CardData:
    """Complete data needed to render a contact card.

    Fields:
        contact: Contact record from DB
        call_state: Current call state from Redis
        msg_id: Telegram message_id of the card for edit (None if not sent yet)
        phones: Contact phones from contact_phones table
    """

    contact: Contact
    call_state: ContactState
    msg_id: int | None
    phones: list[ContactPhone] = field(default_factory=list)
    archive: ArchiveHistory | None = None
