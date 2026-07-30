"""Bilingual board strings (RU / UZ via `_t`). The lab group renders hard-UZ;
the RU half is kept only so the manager-spec "All strings" table has the pair.
This file is the SINGLE source the spec table is built from — keep UZ correct.
"""

from collections.abc import Callable
from dataclasses import dataclass

from apps.lab.models.enums import FileVerdict
from libs.core.i18n import _t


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

    # ---- intake: per-file one-shot notices (f8c row 24 — no ladder) ------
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
        # Legacy render only (f8c row 24 / clarify 5): no writer posts this line
        # anymore — QUEUED trail rows still render it. Same string as the QUEUED
        # status line (one source — no spec drift).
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

    # ---- the collapsed card's state line (fix-3 §4.17, item r) -----------
    # One line, one fact, the date INSIDE it — no middle dots, no parentheses.

    @staticmethod
    def waiting_line(date_str: str) -> str:
        """She is expected on this day — the card's state before she arrives."""
        return _t(ru=f"Ждём {date_str}", uz=f"{date_str} kutyapmiz")

    @staticmethod
    def came_line(date_str: str) -> str:
        """She arrived on this day; the panel above is still filling."""
        return _t(ru=f"Пришла {date_str}", uz=f"{date_str} keldi")

    @staticmethod
    def collected_line(date_str: str) -> str:
        """The collection finished on this day — the panel is complete."""
        return _t(ru=f"Всё собрано {date_str}", uz=f"Hammasi yig'ildi {date_str}")

    @staticmethod
    def no_show_line(date_str: str) -> str:
        """She did not come on the day she was due (never the press day)."""
        return _t(ru=f"❌ Не пришла {date_str}", uz=f"❌ Kelmadi {date_str}")

    @staticmethod
    def cancelled_line(date_str: str) -> str:
        """The send was cancelled on this day — the decision is the fact."""
        return _t(ru=f"❌ Отменено {date_str}", uz=f"❌ Bekor qilindi {date_str}")

    @staticmethod
    def bar_counter(filled: int, total: int) -> str:
        """The number under the progress bar — the bar shows the shape, this
        line carries the truth (8 cells cannot express 34 slots exactly)."""
        return _t(ru=f"{filled} из {total}", uz=f"{filled} / {total}")

    @staticmethod
    def collected_short(n: int) -> str:
        # Degrade-path summary line (design §4.11C) — count only, no total.
        return _t(ru=f"✅ Собрано {n}", uz=f"✅ Yig'ildi {n}")

    # ---- formatter -------------------------------------------------------
    @staticmethod
    def card_line(*parts: str) -> str:
        """Join non-empty caption parts with the ` · ` separator."""
        return " · ".join(p for p in parts if p)


# Per-verdict status lines. Kept as a dispatch dict so `status_line` is total over
# FileVerdict (a new verdict without a line fails the verdict-coverage test).
# F2-50: every line's emoji + outcome word is bold — the ONE exception is
# MISSING_FOLLICLE_COUNT's UZ variant, where only the summary clause (before
# the em dash) bolds; its "ask" clause stays plain (owner's rule: the text
# next to the emoji is bold, the explanation under/after it is plain).
_STATUS_LINES: dict[FileVerdict, Callable[[], str]] = {
    FileVerdict.ACCEPTED: lambda: _t(
        ru="<b>🟢 Принято</b>", uz="<b>🟢 Qabul qilindi</b>"
    ),
    # fix-1 D4: ACCEPTED_STALE is legacy-read only (no writer) — the line stays to
    # render pre-existing LAB dev trails that still carry the verdict.
    FileVerdict.ACCEPTED_STALE: lambda: _t(
        ru="<b>🟢 Принято, старше недели</b>",
        uz="<b>🟢 Qabul qilindi, bir haftadan eski</b>",
    ),
    FileVerdict.REJECTED_FOREIGN: lambda: _t(
        ru="<b>⛔ Другое имя</b>", uz="<b>⛔ Boshqa ism</b>"
    ),
    FileVerdict.REJECTED_OLD: lambda: _t(
        ru="<b>⛔ Старше 2 недель</b>", uz="<b>⛔ 2 haftadan eski</b>"
    ),
    FileVerdict.NOT_IN_PANEL: lambda: _t(
        ru="<b>⛔ Нет в списке</b>", uz="<b>⛔ Ro'yxatda yo'q</b>"
    ),
    FileVerdict.DUPLICATE: lambda: _t(ru="<b>🔁 Дубликат</b>", uz="<b>🔁 Dublikat</b>"),
    FileVerdict.NOT_A_FORM: lambda: _t(
        ru="<b>⚠️ Не результат анализа</b>", uz="<b>⚠️ Tahlil natijasi emas</b>"
    ),
    FileVerdict.UNREADABLE: lambda: _t(
        ru="<b>⚠️ Не удалось прочитать</b>", uz="<b>⚠️ O'qib bo'lmadi</b>"
    ),
    FileVerdict.QUEUED: lambda: _t(
        ru="<b>⏳ Ожидает обработки</b>", uz="<b>⏳ Tanishishni kutmoqda</b>"
    ),
    FileVerdict.NOT_AN_ULTRASOUND: lambda: _t(
        ru="<b>⚠️ Это не видео УЗИ</b>", uz="<b>⚠️ Bu UZI videosi emas</b>"
    ),
    # fix-2b §4.3: the anti-fraud reject — this file's bytes are already slotted
    # for another girl (the reply appends ": {her name}" via file_reply).
    FileVerdict.REJECTED_DUPLICATE_FOREIGN: lambda: _t(
        ru="<b>⛔ Файл другой девушки</b>", uz="<b>⛔ Boshqa qizning fayli</b>"
    ),
    # ф3 §4.2 donor AFC seatbelt: slot stays open — ask the lab to add the count.
    # F2-50 Clarify 11: only the SUMMARY clause bolds — the UZ "ask" clause
    # after the dash stays plain (RU has no ask clause, so its whole line bolds).
    FileVerdict.MISSING_FOLLICLE_COUNT: lambda: _t(
        ru="<b>⚠️ Нет подсчёта фолликулов</b>",
        uz="<b>⚠️ Follikulalar soni yo'q</b> — uzistdan qo'shishni so'rang",
    ),
}
