"""Inbox item button labels (f7 §4.9). RU pair per the parent design; the UZ
mirror is the standard pair from project memory (flagged for owner review)."""

from dataclasses import dataclass

from libs.core.i18n import _t


@dataclass(frozen=True, slots=True)
class InboxTemplates:
    """The two blue buttons under an unread partner-message item."""

    @staticmethod
    def btn_reply() -> str:
        """Enter the reply dialog seeded with the answered question."""
        return _t(ru="Ответить", uz="Javob berish")

    @staticmethod
    def btn_read() -> str:
        """Mark the item seen and delete its message."""
        return _t(ru="Прочитано", uz="O'qildi")
