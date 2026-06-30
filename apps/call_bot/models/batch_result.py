"""BatchResult — contacts plus the keyset cursor for the next batch."""

from dataclasses import dataclass

from apps.call_bot.models.contact import Contact


@dataclass(frozen=True, slots=True)
class BatchResult:
    """A built batch and the cursor to persist.

    cursor is the max id of the NORMAL (keyset-filled) portion, NEVER a
    prepended high-id ad lead — otherwise the next batch would skip everyone
    between the old cursor and the ad lead's id.
    """

    contacts: list[Contact]
    cursor: int
