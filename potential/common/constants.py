"""Potential constants — page size, topic copy, filter keys."""

from typing import Final

from libs.i18n import _t

PAGE_SIZE: Final[int] = 10

TOPIC_TITLE_RU: Final[str] = "⭐ Потенциальные"
TOPIC_TITLE_UZ: Final[str] = "⭐ Potensial"
TOPIC_ICON_EMOJI: Final[str] = "⭐"


def topic_title() -> str:
    """Localized topic title — uses `_lang_var` (set by LangMiddleware)."""
    return _t(ru=TOPIC_TITLE_RU, uz=TOPIC_TITLE_UZ)
