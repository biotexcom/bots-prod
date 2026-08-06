"""Every word of the identity confrontation (queue №3, the ACCEPTED layout).

The owner iterated this wording message-by-message on 2026-08-04 (probes
4446–4470), so the RUSSIAN half is verbatim his and must not be "improved". The
Uzbek half is the session's own duty and is never brought to him for review.

The LAYOUT is code (`render/identity_confrontation.py`); this module owns only
the strings, per `templates.md` §1.
"""

from __future__ import annotations

from libs.core.i18n import _t

# The count is spoken in WORDS, never digits — the owner's accepted line reads
# «Похожих девушек две:», not «Похожих девушек 2:». Ten is the search cap
# (queue №5), so the table is complete by construction.
_RU_NUMERALS: dict[int, str] = {
    1: "одна",
    2: "две",
    3: "три",
    4: "четыре",
    5: "пять",
    6: "шесть",
    7: "семь",
    8: "восемь",
    9: "девять",
    10: "десять",
}
_UZ_NUMERALS: dict[int, str] = {
    1: "bitta",
    2: "ikkita",
    3: "uchta",
    4: "to'rtta",
    5: "beshta",
    6: "oltita",
    7: "yettita",
    8: "sakkizta",
    9: "to'qqizta",
    10: "o'nta",
}


class ConfrontationTemplates:
    """The confrontation's strings. Frozen wording — see the module docstring."""

    @staticmethod
    def read_passport_prefix() -> str:
        """The header's opening, up to the bolded NAME node."""
        return _t(ru="Прочитал паспорт: ", uz="Pasportni o'qidim: ")

    @staticmethod
    def read_passport_suffix() -> str:
        """What closes the header sentence after the NAME."""
        return _t(ru=".", uz=".")

    @staticmethod
    def similar_count(n: int) -> str:
        """«Похожих девушек две:» — the count line, on its own paragraph.

        The owner's accepted string keeps the noun in the genitive plural for
        every count above one, so this does NOT go through `_plural_ru`: that
        helper would produce «девушки» for 2–4 and break his wording."""
        if n == 1:
            return _t(ru="Похожая девушка одна:", uz="O'xshash qiz bitta:")
        return _t(
            ru=f"Похожих девушек {_RU_NUMERALS[n]}:",
            uz=f"O'xshash qizlar {_UZ_NUMERALS[n]}:",
        )

    @staticmethod
    def matched_prefix() -> str:
        """What opens the «Совпадает: …» line inside a candidate's block."""
        return _t(ru="Совпадает: ", uz="Mos keladi: ")

    @staticmethod
    def field_passport_no() -> str:
        """Named, never printed — the shown photo carries the number itself."""
        return _t(ru="номер паспорта", uz="pasport raqami")

    @staticmethod
    def field_dob() -> str:
        """Named while her photo is on screen; printed as a date when it is not."""
        return _t(ru="день рождения", uz="tug'ilgan sana")

    @staticmethod
    def unknown_name() -> str:
        """A candidate row with no stored name still needs a summary to press."""
        return _t(ru="без имени", uz="ismsiz")

    @staticmethod
    def btn_no_match() -> str:
        """Always the LAST row, alone — «none of these is her»."""
        return _t(ru="✖️ Совпадений нет", uz="✖️ Mos kelmadi")

    @staticmethod
    def toast_already_answered() -> str:
        """A second press on a message whose keyboard is already stripped."""
        return _t(ru="Уже ответили", uz="Allaqachon javob berilgan")

    @staticmethod
    def toast_linked() -> str:
        """The toast after a number press — the cards are now linked."""
        return _t(ru="Связала карточки", uz="Kartalar bog'landi")

    @staticmethod
    def toast_refuted() -> str:
        """The toast after «✖️ Совпадений нет» — every listed pair is closed."""
        return _t(ru="Записала: это не она", uz="Yozib oldim: bu u emas")
