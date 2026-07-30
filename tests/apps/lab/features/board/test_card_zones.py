"""The collapsed board card — three zones (fix-3 §4.17, item r).

Owner's mockups: her name on top, her state in the middle (with the date INSIDE
the state line, and from arrival a progress bar above it), her manager last. No
middle dots, no parenthesised dates.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime

import pytest

from apps.lab.features.board.card_dates import CardDates
from apps.lab.features.board.intake_render import card_caption, progress_bar
from apps.lab.features.board.templates import BoardTemplates
from apps.lab.models.enums import LabProgram
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import LabSnapshot, build_initial_snapshot
from libs.core.i18n import _lang_var

_NAME = "Rahmonova Oygul Anvarovna"
# The surrogate panel's slot count — the counter states the truth the 8-cell
# bar cannot, so the tests read it from the panel rather than hardcoding it.
_TOTAL = len(build_initial_snapshot(LabProgram.SURROGATE, None).slots)


def _snapshot(
    program: LabProgram, *, filled: int = 0, collected: bool = False
) -> LabSnapshot:
    snap = build_initial_snapshot(program, _NAME)
    slots = [
        s.model_copy(update={"filled": i < filled}) for i, s in enumerate(snap.slots)
    ]
    update: dict[str, object] = {"slots": slots}
    if collected:
        update |= {
            "collected": True,
            "collected_at": datetime(2026, 7, 29, 20, 0, tzinfo=UTC),  # the 30th in UZ
        }
    return snap.model_copy(update=update)


# ---- zone 2: the progress bar ------------------------------------------------


@pytest.mark.parametrize(
    ("filled", "total", "green", "white"),
    [
        (0, 34, 0, 8),  # arrived, nothing yet — an EMPTY bar, never no bar
        (12, 34, 3, 5),  # 12/34 scaled onto 8 cells
        (34, 34, 8, 0),  # everything in
        (1, 34, 1, 7),  # design §4.17: EMPTY means «until the first result»,
        # so one result must light one cell even when the maths rounds to zero
    ],
)
def test_the_bar_scales_onto_eight_cells(
    filled: int, total: int, green: int, white: int
) -> None:
    bar = progress_bar(filled, total)
    assert bar.count("🟩") == green
    assert bar.count("⬜") == white


def test_an_empty_panel_renders_no_bar_at_all() -> None:
    # Defensive: a program with no slots must not divide by zero.
    assert progress_bar(0, 0) == ""


# ---- the three zones ---------------------------------------------------------


def test_the_header_is_her_program_and_her_short_name(
    make_lab_send: Callable[..., LabSend],
) -> None:
    send = make_lab_send(status="announced", appointment_date=date(2026, 7, 25))

    header = card_caption(
        send, _snapshot(send.program), expanded=False, manager="Дана"
    ).splitlines()[0]

    assert header == "<b>🤰 Rahmonova O.A.</b>"


def test_a_waiting_card_names_the_day_she_is_expected(
    make_lab_send: Callable[..., LabSend],
) -> None:
    _lang_var.set("uz")
    send = make_lab_send(status="announced", appointment_date=date(2026, 7, 25))

    caption = card_caption(
        send, _snapshot(send.program), expanded=False, manager="Дана"
    )

    assert BoardTemplates.waiting_line("25 iyul") in caption
    assert "🟩" not in caption and "⬜" not in caption  # no bar before she comes


def test_an_arrived_card_shows_an_empty_bar_over_the_came_day(
    make_lab_send: Callable[..., LabSend],
) -> None:
    _lang_var.set("uz")
    send = make_lab_send(status="arrived", appointment_date=date(2026, 7, 25))

    lines = card_caption(
        send,
        _snapshot(send.program),
        expanded=False,
        manager="Дана",
        dates=CardDates(came_on=date(2026, 7, 27)),
    ).splitlines()

    assert lines[2] == f"⬜⬜⬜⬜⬜⬜⬜⬜  {BoardTemplates.bar_counter(0, _TOTAL)}"
    assert lines[3] == BoardTemplates.came_line("27 iyul")
    assert lines[4] == "<b>Дана</b>"


def test_a_filling_card_shows_how_much_is_in(
    make_lab_send: Callable[..., LabSend],
) -> None:
    _lang_var.set("uz")
    send = make_lab_send(status="arrived", appointment_date=date(2026, 7, 25))

    caption = card_caption(
        send,
        _snapshot(send.program, filled=12),
        expanded=False,
        manager=None,
        dates=CardDates(came_on=date(2026, 7, 27)),
    )

    assert f"🟩🟩🟩⬜⬜⬜⬜⬜  {BoardTemplates.bar_counter(12, _TOTAL)}" in caption


def test_a_collected_card_shows_a_full_bar_and_the_finished_day(
    make_lab_send: Callable[..., LabSend],
) -> None:
    _lang_var.set("uz")
    send = make_lab_send(status="arrived", appointment_date=date(2026, 7, 25))

    caption = card_caption(
        send,
        _snapshot(send.program, filled=_TOTAL, collected=True),
        expanded=False,
        manager=None,
        dates=CardDates(came_on=date(2026, 7, 27)),
    )

    assert "🟩🟩🟩🟩🟩🟩🟩🟩" in caption
    assert BoardTemplates.collected_line("30 iyul") in caption


@pytest.mark.parametrize(
    ("status", "line"),
    [("no_show", "no_show_line"), ("cancelled", "cancelled_line")],
)
def test_a_closed_card_states_the_end_without_a_bar(
    make_lab_send: Callable[..., LabSend], status: str, line: str
) -> None:
    _lang_var.set("uz")
    send = make_lab_send(status=status, appointment_date=date(2026, 7, 25))

    caption = card_caption(
        send,
        _snapshot(send.program),
        expanded=False,
        manager=None,
        dates=CardDates(closed_at=date(2026, 7, 26)),
    )

    expected = "25 iyul" if status == "no_show" else "26 iyul"
    assert getattr(BoardTemplates, line)(expected) in caption
    assert "🟩" not in caption and "⬜" not in caption


def test_the_collapsed_card_carries_no_middle_dots_and_no_parentheses(
    make_lab_send: Callable[..., LabSend],
) -> None:
    # The owner's two hard style rules for this card (design §4.17).
    _lang_var.set("uz")
    send = make_lab_send(status="arrived", appointment_date=date(2026, 7, 25))

    caption = card_caption(
        send,
        _snapshot(send.program, filled=3),
        expanded=False,
        manager="Дана",
        dates=CardDates(came_on=date(2026, 7, 27)),
    )

    assert " · " not in caption
    assert "(" not in caption and ")" not in caption


def test_expanding_still_appends_the_untouched_checklist(
    make_lab_send: Callable[..., LabSend],
) -> None:
    _lang_var.set("uz")
    send = make_lab_send(status="arrived")
    snapshot = _snapshot(send.program, filled=1)

    expanded = card_caption(send, snapshot, expanded=True, manager=None)
    collapsed = card_caption(send, snapshot, expanded=False, manager=None)

    assert expanded.startswith(collapsed)
    assert "⬜ Umumiy siydik tahlili" in expanded  # a checklist line, unchanged


# ---- the six state lines, both halves ---------------------------------------


@pytest.mark.parametrize(
    ("method", "ru", "uz"),
    [
        ("waiting_line", "Ждём 25 июля", "25 iyul kutyapmiz"),
        ("came_line", "Пришла 27 июля", "27 iyul keldi"),
        ("collected_line", "Всё собрано 30 июля", "Hammasi yig'ildi 30 iyul"),
        ("no_show_line", "❌ Не пришла 25 июля", "❌ Kelmadi 25 iyul"),
        ("cancelled_line", "❌ Отменено 26 июля", "❌ Bekor qilindi 26 iyul"),
    ],
)
def test_every_state_line_has_both_halves(method: str, ru: str, uz: str) -> None:
    _lang_var.set("ru")
    assert getattr(BoardTemplates, method)(_RU_DAYS[method]) == ru
    _lang_var.set("uz")
    assert getattr(BoardTemplates, method)(_UZ_DAYS[method]) == uz


_RU_DAYS = {
    "waiting_line": "25 июля",
    "came_line": "27 июля",
    "collected_line": "30 июля",
    "no_show_line": "25 июля",
    "cancelled_line": "26 июля",
}
_UZ_DAYS = {
    "waiting_line": "25 iyul",
    "came_line": "27 iyul",
    "collected_line": "30 iyul",
    "no_show_line": "25 iyul",
    "cancelled_line": "26 iyul",
}


def test_the_counter_has_both_halves() -> None:
    _lang_var.set("ru")
    assert BoardTemplates.bar_counter(12, 34) == "12 из 34"
    _lang_var.set("uz")
    assert BoardTemplates.bar_counter(12, 34) == "12 / 34"
