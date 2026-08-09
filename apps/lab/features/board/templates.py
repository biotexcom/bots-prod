"""Bilingual board strings (RU / UZ via `_t`). Both halves are LIVE since T28 —
a lab holds a UZ room and a RU room and the same card is painted into each, so
the RU strings are read by real people, not only by the manager-spec table.
This file is the SINGLE source the spec table is built from — keep UZ correct.
"""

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
    def file_count(count: int) -> str:
        """The anketa row's live page counter — plain, no parentheses (owner
        2026-08-09): «Анкета 2 файла» / «Anketa 2 fayl», growing per page."""
        return _t(ru=f"{count} файла", uz=f"{count} fayl")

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

# Owner 2026-08-09 (live acceptance): «заглушек больше нет вообще» — EVERY
# refusal's FACT is code's and its SENTENCE is Claude's, in the brain's own
# words under its principles. The fixed template lines («⛔ Ro'yxatda yo'q»…)
# are DELETED, not kept as fallbacks: a canned refusal reply is a rejected
# change. QUEUED is the one non-member: legacy-read only (no writer since
# lab-one §4.16), a dev trail row repaint stays silent instead of forking.
# Read in TWO places in `lab_intake_service.py`, answering different
# questions: `_post_trail_outcome` («should this file SPEAK») and
# `_find_reusable_trail` («may this stored outcome be COPIED») — the comment
# at the second site says why that is not the defect the silence drift-lock
# forbids.
BRAIN_WORDED_VERDICTS: Final[frozenset[FileVerdict]] = frozenset(
    {
        FileVerdict.REJECTED_WRONG_DOB,
        FileVerdict.REJECTED_FOREIGN,
        FileVerdict.REJECTED_OLD,
        FileVerdict.NOT_IN_PANEL,
        FileVerdict.DUPLICATE,
        FileVerdict.NOT_A_FORM,
        FileVerdict.UNREADABLE,
        FileVerdict.NOT_AN_ULTRASOUND,
        FileVerdict.REJECTED_DUPLICATE_FOREIGN,
        FileVerdict.MISSING_FOLLICLE_COUNT,
    }
)

# The per-verdict template table is GONE (owner 2026-08-09: no canned refusal
# replies) — every refusal above speaks through the brain instead. QUEUED is
# silent legacy; ACCEPTED/ACCEPTED_STALE are silent by design.
