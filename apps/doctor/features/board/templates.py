"""Doctor board UI strings. The doctor group renders hard-RU (force_ru), but the
bilingual rule still holds (templates.md §11): every string is `_t(ru, uz)` with a
UZ mirror (dormant until a doctor surface flips language). The delivery-caption
headers (УЗИ/Кровь/Анкета/Рекомендовано) are owner-approved RU wording."""

from __future__ import annotations

from dataclasses import dataclass

from libs.core.i18n import _plural_ru, _plural_uz, _t

# The analyses-summary headings (fix-4 §2.3), keyed by `AnalysisCategory` value.
# A dict rather than eleven methods: the set is a closed vocabulary that is read
# in ONE place, and a per-member method would only spread it out.
_CATEGORY_TITLES: dict[str, tuple[str, str]] = {
    "blood_urine": ("Кровь и моча", "Qon va siydik"),
    "smears": ("Мазки", "Surtmalar"),
    "torch": ("TORCH", "TORCH"),
    "hormones": ("Гормоны", "Gormonlar"),
    "coagulation": ("Свёртываемость", "Ivish"),
    "blood_group": ("Группа крови", "Qon guruhi"),
    "metabolism": ("Обмен", "Modda almashinuvi"),
    "liver": ("Печень", "Jigar"),
    "infections": ("Инфекции", "Infeksiyalar"),
    "pcr": ("ПЦР", "PZR"),
    "other": ("Прочее", "Boshqa"),
}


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
        """The УЗИ summary's header word (bold applied by the composer). Lost
        its trailing colon in fix-4 — the head line reads «УЗИ — видео + …»."""
        return _t(ru="УЗИ", uz="UZI")

    @staticmethod
    def video_plus_conclusions(n: int) -> str:
        """«видео + 5 заключений» — what the one ultrasound album contains."""
        return _t(
            ru=f"видео + {n} {_plural_ru(n, 'заключение', 'заключения', 'заключений')}",
            uz=f"video + {n} {_plural_uz(n, 'xulosa', 'xulosa')}",
        )

    @staticmethod
    def all_zones_clean() -> str:
        """The clean-ultrasound verdict."""
        return _t(
            ru="✅ все зоны без эхопатологии",
            uz="✅ barcha zonalar exopatologiyasiz",
        )

    @staticmethod
    def findings_count(n: int) -> str:
        """«⚠️ 2 с находками» — the with-findings ultrasound verdict."""
        return _t(
            ru=f"⚠️ {n} с находками",
            uz=f"⚠️ {n} ta topilma bilan",
        )

    @staticmethod
    def no_echo_pathology() -> str:
        """The tail of the clean-zones line."""
        return _t(ru="без эхопатологии", uz="exopatologiyasiz")

    @staticmethod
    def blood_header() -> str:
        """The blood-analyses delivery-caption header."""
        return _t(ru="Кровь:", uz="Qon:")

    @staticmethod
    def anketa_header() -> str:
        """The анкета delivery-caption header."""
        return _t(ru="Анкета", uz="Anketa")

    # ── fix-4 F2-55-доп-2: the analyses summary ─────────────────────────────
    # Owner's formatting rule for every head line: the separator is a SPACE,
    # never a dot («28 позиций ✅ все в норме», NOT «28 позиций · ✅ …»).

    @staticmethod
    def analyses_header() -> str:
        """The one analyses summary's header word."""
        return _t(ru="Анализы", uz="Tahlillar")

    @staticmethod
    def positions_count(n: int) -> str:
        """«28 позиций» — how many panel positions the summary covers."""
        return _t(
            ru=f"{n} {_plural_ru(n, 'позиция', 'позиции', 'позиций')}",
            uz=f"{n} {_plural_uz(n, 'pozitsiya', 'pozitsiya')}",
        )

    @staticmethod
    def all_in_norm() -> str:
        """The clean-summary verdict."""
        return _t(ru="✅ все в норме", uz="✅ hammasi normada")

    @staticmethod
    def deviations_count(n: int) -> str:
        """«⚠️ 2 отклонения» — the deviating-summary verdict."""
        return _t(
            ru=f"⚠️ {n} {_plural_ru(n, 'отклонение', 'отклонения', 'отклонений')}",
            uz=f"⚠️ {n} {_plural_uz(n, "og'ish", "og'ishlar")}",
        )

    @staticmethod
    def norm_prefix() -> str:
        """The «— норма 3.9–5.6» reference prefix on a deviation line."""
        return _t(ru="норма", uz="norma")

    @staticmethod
    def analysis_category(category: str) -> str:
        """A summary heading, by `AnalysisCategory` VALUE (a plain str keeps
        this templates module free of a services import)."""
        ru, uz = _CATEGORY_TITLES[category]
        return _t(ru=ru, uz=uz)

    @staticmethod
    def sheets_count(n: int) -> str:
        """«3 листа» — the questionnaire album's page count."""
        return _t(
            ru=f"{n} {_plural_ru(n, 'лист', 'листа', 'листов')}",
            uz=f"{n} {_plural_uz(n, 'varaq', 'varaq')}",
        )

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
    def no_follicles_warn() -> str:
        """Warning when the follicles are missing from the pelvic бланк — the
        second half of F2-58's only surviving check. Corpus basis: follicles
        with numbers appear in 222 of 229 real pelvic protocols, so their
        absence is an anomaly worth the doctor's eye."""
        return _t(
            ru="⚠️ Фолликулы не указаны",
            uz="⚠️ Follikulalar ko'rsatilmagan",
        )

    @staticmethod
    def no_endometrium_warn() -> str:
        """Warning when the endometrium measurement is missing from the бланк."""
        return _t(
            ru="⚠️ Эндометрий в заключении не указан",
            uz="⚠️ Xulosada endometriy ko'rsatilmagan",
        )

    # ── fix-4 F2-60 §5: the card STATUS line ────────────────────────────────
    # The card's own vocabulary, distinct from the topic-title glyphs: F2-60 §5
    # uses 💊 on the card where F2-68 §1 uses 🤒 in the title. Both are the
    # owner's own words for different surfaces — neither is "unified".
    # The line carries NO date (F2-60 §1: the date lives in the header alone).

    @staticmethod
    def status_waiting() -> str:
        """No committed verdict yet — she is waiting on the doctor."""
        return _t(ru="🔵 Ждёт заключения", uz="🔵 Xulosa kutilmoqda")

    @staticmethod
    def status_approved() -> str:
        """`approved` with no treatment prescribed."""
        return _t(ru="🟢 Подходит", uz="🟢 Mos keladi")

    @staticmethod
    def status_approved_treatment() -> str:
        """`approved` that carries a treatment plan."""
        return _t(
            ru="🟢 Подходит 💊 назначено лечение",
            uz="🟢 Mos keladi 💊 davolash tayinlandi",
        )

    @staticmethod
    def status_cure_first() -> str:
        """`cure_first` — treat her before the programme decision."""
        return _t(ru="💊 Сначала лечение", uz="💊 Avval davolash")

    @staticmethod
    def status_preliminary() -> str:
        """`preliminary_approved` (F2-67) — fits, on an incomplete panel."""
        return _t(ru="🧪 Предварительно подходит", uz="🧪 Oldindan mos keladi")

    @staticmethod
    def status_rejected() -> str:
        """`rejected`."""
        return _t(ru="🔴 Не подходит", uz="🔴 Mos kelmaydi")

    # ── ф5 caption tails after the verdict commits (§4.8-4) ─────────────────

    @staticmethod
    def tail_fits() -> str:
        """Caption tail of an `approved` verdict with no plan."""
        return _t(ru="🟢 Подходит", uz="🟢 Mos keladi")

    @staticmethod
    def tail_fits_plan() -> str:
        """Caption tail of an `approved` verdict that carries treatment."""
        return _t(ru="🟢🤒 Подходит, лечение", uz="🟢🤒 Mos keladi, davolash")

    @staticmethod
    def tail_cure() -> str:
        """Caption tail of a `cure_first` verdict."""
        return _t(ru="🤒🧪 Лечение и анализы", uz="🤒🧪 Davolash va tahlillar")

    @staticmethod
    def tail_preliminary() -> str:
        """Caption tail of a `preliminary_approved` verdict (fix-4 F2-67)."""
        return _t(ru="🧪 Предварительно подходит", uz="🧪 Oldindan mos keladi")

    @staticmethod
    def tail_reject() -> str:
        """Caption tail of a `rejected` verdict."""
        return _t(ru="🔴 Не подходит", uz="🔴 Mos kelmaydi")
