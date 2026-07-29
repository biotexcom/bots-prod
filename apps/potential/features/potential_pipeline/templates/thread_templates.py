"""Thread-message button labels (fix-2 §4.5) — bilingual per templates.md §11."""

from __future__ import annotations

from dataclasses import dataclass

from libs.core.i18n import _t


@dataclass(frozen=True, slots=True)
class ThreadTemplates:
    """The thread's two buttons and its read toast."""

    @staticmethod
    def reply_label() -> str:
        """[Ответить] — binds the manager's next text to this conversation."""
        return _t(ru="Ответить", uz="Javob berish")

    @staticmethod
    def read_label() -> str:
        """[Прочитано] — closes the round; the next message starts fresh."""
        return _t(ru="Прочитано", uz="O'qildi")

    @staticmethod
    def read_toast() -> str:
        """What the press answers with."""
        return _t(ru="Прочитано", uz="O'qildi")
