"""Bilingual board strings (RU / UZ via `_t`). The lab group renders hard-UZ;
the RU half is kept only so the manager-spec "All strings" table has the pair.
This file is the SINGLE source the spec table is built from — keep UZ correct.
"""

from collections.abc import Callable
from dataclasses import dataclass

from lab.models.enums import FileVerdict
from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class BoardTemplates:
    # ---- buttons ---------------------------------------------------------
    @staticmethod
    def list_show() -> str:
        return _t(ru="📋 Список", uz="📋 Ro'yxat")

    @staticmethod
    def list_hide() -> str:
        return _t(ru="📋 Скрыть", uz="📋 Yashirish")

    @staticmethod
    def came() -> str:
        return _t(ru="✅ Пришла", uz="✅ Keldi")

    @staticmethod
    def not_came() -> str:
        return _t(ru="❌ Не пришла", uz="❌ Kelmadi")

    @staticmethod
    def confirm_came() -> str:
        return _t(ru="✅ Да, пришла", uz="✅ Ha, keldi")

    @staticmethod
    def confirm_not_came() -> str:
        return _t(ru="❌ Да, не пришла", uz="❌ Ha, kelmadi")

    @staticmethod
    def back_no() -> str:
        return _t(ru="◀ Нет", uz="◀ Yo'q")

    @staticmethod
    def topic() -> str:
        return _t(ru="📂 Топик", uz="📂 Mavzu")

    @staticmethod
    def open_topic() -> str:
        return _t(ru="📂 Открыть топик →", uz="📂 Mavzuni ochish →")

    @staticmethod
    def topic_ready() -> str:
        # Text of the transient self-deleting jump message (carries the URL button).
        return _t(ru="📂 Топик готов", uz="📂 Mavzu tayyor")

    # ---- caption fragments ----------------------------------------------
    @staticmethod
    def waiting() -> str:
        return _t(ru="⏳ Ждём", uz="⏳ Kutyapmiz")

    @staticmethod
    def arrived_waiting_results() -> str:
        return _t(
            ru="✅ Пришла · ⏳ ждём результаты",
            uz="✅ Keldi · ⏳ natijani kutyapmiz",
        )

    @staticmethod
    def not_arrived_yet() -> str:
        # 🔴 reply when a file is dropped in a personal topic before arrival.
        return _t(ru="🔴 Девушка ещё не пришла", uz="🔴 Qiz hali kelmadi")

    @staticmethod
    def send_photo_not_video() -> str:
        # Video intake is LAB2b — until then a УЗИ is slotted by photo/screenshot.
        return _t(
            ru="🎞 Видео пока не принимается — пришлите фото или скриншот",
            uz="🎞 Video hozircha qabul qilinmaydi — rasm yoki skrinshot yuboring",
        )

    @staticmethod
    def board_header() -> str:
        return _t(
            ru=(
                "🧪 <b>Анализы</b>\n\n"
                "Здесь появляется карточка на каждую девушку, отправленную "
                "на анализы. Отметьте «✅ Пришла» или «❌ Не пришла» и "
                "откройте топик кнопкой «📂 Топик»."
            ),
            uz=(
                "🧪 <b>Tahlillar</b>\n\n"
                "Bu yerda tahlilga yuborilgan har bir qiz uchun karta "
                "paydo bo'ladi. «✅ Keldi» yoki «❌ Kelmadi» deb belgilang "
                "va «📂 Mavzu» tugmasi bilan mavzuni oching."
            ),
        )

    # ---- intake: per-file status lines (design §3) ----------------------
    @staticmethod
    def status_line(verdict: FileVerdict) -> str:
        """The fixed code-set first line of a per-file reply (hard-UZ on screen)."""
        return _STATUS_LINES[verdict]()

    @staticmethod
    def uploading() -> str:
        return _t(ru="⏳ Загружаю", uz="⏳ Yuklanmoqda")

    @staticmethod
    def recognizing() -> str:
        return _t(ru="🔎 Проверяю", uz="🔎 Tekshiryapman")

    # ---- intake: video stage placeholders (LAB2b) -----------------------
    @staticmethod
    def video_uploading() -> str:
        return _t(ru="⏳ Загружаю видео", uz="⏳ Video yuklanmoqda")

    @staticmethod
    def video_checking() -> str:
        return _t(ru="🔎 Проверяю УЗИ", uz="🔎 UZI tekshirilmoqda")

    @staticmethod
    def video_needs_local_server() -> str:
        # Dev-only: shown when LAB__BOT_API_BASE_URL is unset (no local Bot API
        # server). In prod the server is always configured, so this never appears.
        return _t(
            ru="🎞 Видео обрабатывается только на сервере — недоступно в этом окружении",
            uz="🎞 Video faqat serverda qayta ishlanadi — bu muhitda mavjud emas",
        )

    @staticmethod
    def queued_line() -> str:
        # Same string as the QUEUED status line (one source — no spec drift).
        return BoardTemplates.status_line(FileVerdict.QUEUED)

    # ---- intake: aggregate header states (board caption ↔ topic header) --
    @staticmethod
    def checking_header(n: int, m: int) -> str:
        return _t(ru=f"⏳ Проверяю {n}/{m}", uz=f"⏳ Tekshiraman {n}/{m}")

    @staticmethod
    def collecting_header(n: int, m: int) -> str:
        return _t(ru=f"🟡 Собираю {n}/{m}", uz=f"🟡 Yig'yapman {n}/{m}")

    @staticmethod
    def collected_header(m: int) -> str:
        return _t(ru=f"🟢 Собрано {m}/{m}", uz=f"🟢 Yig'ildi {m}/{m}")

    # ---- formatter -------------------------------------------------------
    @staticmethod
    def card_line(*parts: str) -> str:
        """Join non-empty caption parts with the ` · ` separator."""
        return " · ".join(p for p in parts if p)


# Per-verdict status lines. Kept as a dispatch dict so `status_line` is total over
# FileVerdict (a new verdict without a line fails the verdict-coverage test).
_STATUS_LINES: dict[FileVerdict, Callable[[], str]] = {
    FileVerdict.ACCEPTED: lambda: _t(ru="🟢 Принято", uz="🟢 Qabul qilindi"),
    FileVerdict.ACCEPTED_STALE: lambda: _t(
        ru="🟢 Принято, старше недели", uz="🟢 Qabul qilindi, bir haftadan eski"
    ),
    FileVerdict.REJECTED_FOREIGN: lambda: _t(ru="⛔ Другое имя", uz="⛔ Boshqa ism"),
    FileVerdict.REJECTED_OLD: lambda: _t(
        ru="⛔ Старше 2 месяцев", uz="⛔ 2 oydan eski"
    ),
    FileVerdict.NOT_IN_PANEL: lambda: _t(ru="⛔ Нет в списке", uz="⛔ Ro'yxatda yo'q"),
    FileVerdict.DUPLICATE: lambda: _t(ru="🔁 Дубликат", uz="🔁 Dublikat"),
    FileVerdict.NOT_A_FORM: lambda: _t(
        ru="⚠️ Не результат анализа", uz="⚠️ Tahlil natijasi emas"
    ),
    FileVerdict.UNREADABLE: lambda: _t(
        ru="⚠️ Не удалось прочитать", uz="⚠️ O'qib bo'lmadi"
    ),
    FileVerdict.QUEUED: lambda: _t(
        ru="⏳ Ожидает обработки", uz="⏳ Tanishishni kutmoqda"
    ),
    FileVerdict.NOT_AN_ULTRASOUND: lambda: _t(
        ru="⚠️ Это не видео УЗИ", uz="⚠️ Bu UZI videosi emas"
    ),
}
