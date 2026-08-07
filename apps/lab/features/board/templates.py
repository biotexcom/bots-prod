"""Bilingual board strings (RU / UZ via `_t`). Both halves are LIVE since T28 —
a lab holds a UZ room and a RU room and the same card is painted into each, so
the RU strings are read by real people, not only by the manager-spec table.
This file is the SINGLE source the spec table is built from — keep UZ correct.
"""

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from apps.lab.models.enums import FileVerdict
from libs.core.i18n import _t


class LabTransportMode(StrEnum):
    """How this process fetches lab files (lab-one §4.18).

    LOCAL — a Bot API server on the shared volume: `get_file` returns an on-disk
    path and the bytes never stream through us, so size is not a limit.
    CLOUD — Telegram's own API: files stream through this process and stop at
    ~20 MB, which is smaller than a УЗИ clip.
    """

    LOCAL = "local"
    CLOUD = "cloud"


@dataclass(frozen=True, slots=True)
class BoardTemplates:
    # ---- buttons ---------------------------------------------------------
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
    def card() -> str:
        """The way BACK: from the pinned topic card to her board card (T32)."""
        return _t(ru="🗂 Карточка", uz="🗂 Kartochka")

    @staticmethod
    def round_already_closed() -> str:
        """The arrival press hit a round that has already ended (2026-08-07).

        A toast, not silence: the press came from a card whose keyboard is out of
        date, and a button that does nothing without saying so reads as a broken
        bot. Says WHAT happened, not what to do — there is nothing to do."""
        return _t(ru="🔴 Раунд уже закрыт", uz="🔴 Bu tur allaqachon yopilgan")

    # ---- caption fragments ----------------------------------------------
    @staticmethod
    def board_topic_title() -> str:
        # item 13: the General topic is renamed to this (plain — Telegram titles
        # have no HTML). Hard-UZ on screen.
        return _t(ru="🧪 Анализы", uz="🧪 Tahlillar")

    # ---- queue №10: the rich card's three collapsed group titles ---------
    # NO counts in the titles — owner 2026-08-04, «не надо писать сколько
    # осталось». The client shows what is left when it expands the group.
    @staticmethod
    def group_analyses() -> str:
        """The rich card's analyses group heading."""
        return _t(ru="Анализы", uz="Tahlillar")

    @staticmethod
    def group_ultrasound() -> str:
        """The rich card's ultrasound group heading."""
        return _t(ru="УЗИ", uz="UZI")

    @staticmethod
    def group_anketa() -> str:
        """The rich card's anketa group heading."""
        return _t(ru="Анкета", uz="Anketa")

    # ---- intake: per-file status lines (design §3) ----------------------
    @staticmethod
    def status_line(verdict: FileVerdict) -> str:
        """The fixed code-set first line of a per-file reply (hard-UZ on screen)."""
        return _STATUS_LINES[verdict]()

    # ---- intake: per-file one-shot notices (f8c row 24 — no ladder) ------
    @staticmethod
    def file_too_large_for_cloud() -> str:
        """The file cannot be fetched at all on this transport — send a smaller one."""
        # lab-one §4.18: a CERTAIN rejection in code voice — this process cannot
        # fetch the file at all, and saying so at once beats a 28 s hang and a
        # park loop the lab cannot read.
        return _t(
            ru="⚠️ Файл слишком большой для этого режима — пришлите файл поменьше",
            uz="⚠️ Fayl bu rejim uchun juda katta — kichikroq fayl yuboring",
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


# Per-verdict status lines. Kept as a dispatch dict so `status_line` is total over
# FileVerdict (a new verdict without a line fails the verdict-coverage test).
# F2-50: every line's emoji + outcome word is bold — the ONE exception is
# MISSING_FOLLICLE_COUNT's UZ variant, where only the summary clause (before
# the em dash) bolds; its "ask" clause stays plain (owner's rule: the text
# next to the emoji is bold, the explanation under/after it is plain).
# lab-one §4.15 (owner 2026-08-03): a file that lands correctly says NOTHING —
# the slot card is the whole confirmation. These verdicts have no line and are
# never rendered; `status_line` is total over the POSTABLE verdicts only.
#
# The rule lives HERE and nowhere else. Its ONE consumer is
# `LabIntakeService._post_trail_outcome`; a call site that re-tested the verdict
# itself would be the same defect in three copies (owner: «чтобы с одного
# места»), which is what the source drift-lock in
# tests/apps/lab/features/board/test_templates.py forbids.
SILENT_VERDICTS: Final[frozenset[FileVerdict]] = frozenset(
    {FileVerdict.ACCEPTED, FileVerdict.ACCEPTED_STALE}
)

# queue §8 (owner 2026-08-05): verdicts whose FACT is code's and whose
# SENTENCE is Claude's. They get NO `_STATUS_LINES` entry — the fixed RU/UZ
# rejection line the backlog once proposed was WITHDRAWN, emoji included.
# Read in TWO places in `lab_intake_service.py`, answering different
# questions: `_post_trail_outcome` («should this file SPEAK») and
# `_find_reusable_trail` («may this stored outcome be COPIED») — the comment
# at the second site says why that is not the defect the silence drift-lock
# forbids.
BRAIN_WORDED_VERDICTS: Final[frozenset[FileVerdict]] = frozenset(
    {FileVerdict.REJECTED_WRONG_DOB}
)

_STATUS_LINES: dict[FileVerdict, Callable[[], str]] = {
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
    # LEGACY-READ, no writer since lab-one §4.16: a park is silent now, so
    # nothing composes this line any more. Kept because `status_line` is a bare
    # dict lookup and a dev trail row stamped `queued` before the change would
    # KeyError a poller repaint. Delete it only together with those rows.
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
