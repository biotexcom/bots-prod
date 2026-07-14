"""Doctor board UI strings. The doctor group renders hard-RU (force_ru), but the
bilingual rule still holds (templates.md §11): every string is `_t(ru, uz)` with a
UZ mirror (dormant until a doctor surface flips language). The delivery-caption
headers (УЗИ/Кровь/Анкета/Рекомендовано) are owner-approved RU wording."""

from __future__ import annotations

from dataclasses import dataclass

from libs.core.i18n import _t


@dataclass(frozen=True, slots=True)
class DoctorBoardTemplates:
    """Bilingual strings for the doctor board card + delivery captions."""

    @staticmethod
    def board_topic_title() -> str:
        """The renamed General-topic title for the doctor board."""
        return _t(ru="Заключения", uz="Xulosalar")

    @staticmethod
    def topic_btn() -> str:
        """The 📂 open-personal-topic button label."""
        return _t(ru="📂 Топик", uz="📂 Mavzu")

    @staticmethod
    def list_show() -> str:
        """The 📋 show-checklist button label."""
        return _t(ru="📋 Список", uz="📋 Ro'yxat")

    @staticmethod
    def list_hide() -> str:
        """The 📋 hide-checklist button label."""
        return _t(ru="📋 Скрыть", uz="📋 Yashirish")

    @staticmethod
    def board_header() -> str:
        """The one-line pinned board header."""
        return _t(ru="🥼 Доска заключений", uz="🥼 Xulosalar doskasi")

    @staticmethod
    def uzi_header() -> str:
        """The УЗИ delivery-caption header (bold applied by the composer)."""
        return _t(ru="УЗИ:", uz="UZI:")

    @staticmethod
    def blood_header() -> str:
        """The blood-analyses delivery-caption header."""
        return _t(ru="Кровь:", uz="Qon:")

    @staticmethod
    def anketa_header() -> str:
        """The анкета delivery-caption header."""
        return _t(ru="Анкета", uz="Anketa")

    @staticmethod
    def recommended_prefix() -> str:
        """The «Рекомендовано:» finding-recommendation prefix."""
        return _t(ru="Рекомендовано:", uz="Tavsiya etiladi:")

    @staticmethod
    def no_uzi_conclusion_warn() -> str:
        """Warning when a УЗИ video arrives without a sonographer's бланк."""
        return _t(
            ru="⚠️ Заключение узиста не приложено",
            uz="⚠️ UZI xulosasi ilova qilinmagan",
        )

    @staticmethod
    def no_endometrium_warn() -> str:
        """Warning when the endometrium measurement is missing from the бланк."""
        return _t(
            ru="⚠️ Эндометрий в заключении не указан",
            uz="⚠️ Xulosada endometriy ko'rsatilmagan",
        )
