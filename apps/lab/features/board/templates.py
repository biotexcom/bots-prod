"""Bilingual board strings (RU / UZ via `_t`). The lab group renders hard-UZ;
the RU half is kept only so the manager-spec "All strings" table has the pair.
This file is the SINGLE source the spec table is built from — keep UZ correct.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from apps.lab.models.enums import FileVerdict
from libs.core.i18n import _t

# The closed set of intake-ladder stages (a file's reply is born ⏳ waiting and
# lives straight to 👀 reading → 🧾 crosscheck → verdict). A strict SUPERSET of
# `libs/llm/mcp/registry.py::ToolLadderStage` — tools never signal "waiting";
# mypy checks the subset direction where an on_stage callback calls ladder_stage.
type LadderStage = Literal["waiting", "reading", "crosscheck"]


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
    def cancelled_rescheduled() -> str:
        # 1d №6: the manager rescheduled — a NEW send replaces this card.
        return _t(ru="📅 Перенесено", uz="📅 Ko'chirildi")

    @staticmethod
    def cancelled_by_manager() -> str:
        return _t(ru="❌ Отменено", uz="❌ Bekor qilindi")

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
    def board_topic_title() -> str:
        # item 13: the General topic is renamed to this (plain — Telegram titles
        # have no HTML). Hard-UZ on screen.
        return _t(ru="🧪 Анализы", uz="🧪 Tahlillar")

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

    # ---- intake: per-file reply ladder (fix-2 §4.11A, item 11) ----------
    @staticmethod
    def ladder_stage(
        stage: LadderStage,
        *,
        seq: int = 0,
    ) -> str:
        # Lively per-stage acks (item 11): each stage carries a small bilingual pool,
        # picked deterministically by the file's arrival index within the send (no
        # RNG — «каждый раз чуть иначе»). A single file → seq 0 → the first entry.
        # The «received» stage is GONE (owner 2026-07-08) — a file's reply is born
        # as the ⏳ waiting anchor and lives straight to 👀 → verdict.
        pool = _LADDER_POOLS[stage]
        return pool[seq % len(pool)]()

    @staticmethod
    def download_retrying() -> str:
        return _t(
            ru="⚠️ Не удалось загрузить, попробую ещё раз",
            uz="⚠️ Yuklab ololmadim, yana urinib ko'raman",
        )

    @staticmethod
    def dead_letter_line() -> str:
        # A dead-lettered file (download or processing exhausted its retries) —
        # the operator's fix is always the same: resend the file.
        return _t(
            ru="⚠️ Не удалось обработать — пришлите этот файл ещё раз",
            uz="⚠️ Yuklab bo'lmadi — shu faylni qayta yuboring",
        )

    @staticmethod
    def queued_line() -> str:
        # Same string as the QUEUED status line (one source — no spec drift).
        return BoardTemplates.status_line(FileVerdict.QUEUED)

    @staticmethod
    def could_not_process() -> str:
        # fix-1 §4.5E: the last-resort per-file reply when a clean operator turn
        # recorded nothing — replaces the false «queued» promise (no paid re-run).
        return _t(
            ru=(
                "Не удалось понять этот файл. Если это анализ — пришлите "
                "бланк чётче. Если это сообщение менеджеру — напишите, "
                "что передать."
            ),
            uz=(
                "Bu faylni tushunolmadim. Tahlil bo'lsa — blankani aniqroq "
                "qilib qayta yuboring. Menejerga xabar bo'lsa — nima "
                "yetkazishni yozing."
            ),
        )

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

    @staticmethod
    def collected_short(n: int) -> str:
        # Degrade-path summary line (design §4.11C) — count only, no total.
        return _t(ru=f"✅ Собрано {n}", uz=f"✅ Yig'ildi {n}")

    # ---- formatter -------------------------------------------------------
    @staticmethod
    def card_line(*parts: str) -> str:
        """Join non-empty caption parts with the ` · ` separator."""
        return " · ".join(p for p in parts if p)


# Per-stage ladder pools (item 11, design §4.11): a bilingual `_t` pool per stage,
# rotated by the file's arrival index so a burst reads a little differently each
# line. Hard-UZ on screen (the RU half only feeds the manager-spec table).
_LADDER_POOLS: dict[LadderStage, tuple[Callable[[], str], ...]] = {
    "waiting": (
        lambda: _t(
            ru="⏳ В очереди, скоро обработаю", uz="⏳ Navbatda, tez orada ko'raman"
        ),
        lambda: _t(ru="🕐 Встал в очередь", uz="🕐 Navbatga turdi"),
    ),
    "reading": (
        lambda: _t(ru="🔎 Читаю…", uz="🔎 O'qiyapman…"),
        lambda: _t(ru="👀 Смотрю…", uz="👀 Qarayapman…"),
        lambda: _t(ru="🧐 Разбираю…", uz="🧐 Tahlil qilyapman…"),
    ),
    "crosscheck": (
        lambda: _t(ru="🧾 Сверяю перед ответом", uz="🧾 Javobdan oldin tekshiryapman"),
        lambda: _t(ru="🧾 Проверяю по списку", uz="🧾 Ro'yxat bo'yicha tekshiryapman"),
    ),
}


# Per-verdict status lines. Kept as a dispatch dict so `status_line` is total over
# FileVerdict (a new verdict without a line fails the verdict-coverage test).
_STATUS_LINES: dict[FileVerdict, Callable[[], str]] = {
    FileVerdict.ACCEPTED: lambda: _t(ru="🟢 Принято", uz="🟢 Qabul qilindi"),
    # fix-1 D4: ACCEPTED_STALE is legacy-read only (no writer) — the line stays to
    # render pre-existing LAB dev trails that still carry the verdict.
    FileVerdict.ACCEPTED_STALE: lambda: _t(
        ru="🟢 Принято, старше недели", uz="🟢 Qabul qilindi, bir haftadan eski"
    ),
    FileVerdict.REJECTED_FOREIGN: lambda: _t(ru="⛔ Другое имя", uz="⛔ Boshqa ism"),
    FileVerdict.REJECTED_OLD: lambda: _t(
        ru="⛔ Старше 2 недель", uz="⛔ 2 haftadan eski"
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
    # fix-2b §4.3: the anti-fraud reject — this file's bytes are already slotted
    # for another girl (the reply appends ": {her name}" via file_reply).
    FileVerdict.REJECTED_DUPLICATE_FOREIGN: lambda: _t(
        ru="⛔ Файл другой девушки", uz="⛔ Boshqa qizning fayli"
    ),
    # ф3 §4.2 donor AFC seatbelt: slot stays open — ask the lab to add the count.
    FileVerdict.MISSING_FOLLICLE_COUNT: lambda: _t(
        ru="⚠️ Нет подсчёта фолликулов",
        uz="⚠️ Follikulalar soni yo'q — uzistdan qo'shishni so'rang",
    ),
}
