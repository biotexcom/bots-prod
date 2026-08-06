import html as _html
from collections.abc import Callable
from datetime import UTC, date, datetime

import pytest
from aiogram.types import RichTextBold

from apps.lab.features.board.card_dates import CardDates
from apps.lab.features.board.intake_render import file_reply
from apps.lab.features.board.rich_card import build_rich_card
from apps.lab.features.board.templates import (
    BRAIN_WORDED_VERDICTS,
    SILENT_VERDICTS,
    BoardTemplates,
)
from apps.lab.models.enums import FileVerdict, LabProgram
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import build_initial_snapshot
from apps.potential.features.potential_pipeline.render.track_b_analyses_line import (
    build_analyses_lines,
)
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.enums import ReasonCode, TrackBStageKind
from libs.core.i18n import _lang_var
from tests.apps.lab.conftest import rich_groups, rich_rows, rich_text

# A call in a default argument is a ruff B008; CardDates is frozen anyway.
_NO_DATES = CardDates()

# The verdicts with NO `_STATUS_LINES` entry, for two different reasons: an
# ACCEPTED file says nothing at all (lab-one §4.15), and a BRAIN-WORDED refusal
# is said by Claude in his own words (queue §8). Both raise KeyError on
# `status_line`, and both are pinned by their own test in test_templates.py.
_NO_TEMPLATE_LINE = SILENT_VERDICTS | BRAIN_WORDED_VERDICTS


def test_file_reply_two_lines_uz() -> None:
    _lang_var.set("uz")
    out = file_reply(FileVerdict.REJECTED_OLD, "AMH, gormonlar")
    assert "AMH, gormonlar" in out
    assert out.splitlines()[0] == BoardTemplates.status_line(FileVerdict.REJECTED_OLD)


def test_rejected_duplicate_foreign_line_uz() -> None:
    _lang_var.set("uz")
    line = BoardTemplates.status_line(FileVerdict.REJECTED_DUPLICATE_FOREIGN)
    assert line == "<b>⛔ Boshqa qizning fayli</b>"


def test_file_reply_names_the_other_girl_uz() -> None:
    _lang_var.set("uz")
    out = file_reply(
        FileVerdict.REJECTED_DUPLICATE_FOREIGN,
        "qon tahlili",
        duplicate_of_name="Karimova Aziza",
    )
    assert out.splitlines()[0] == "<b>⛔ Boshqa qizning fayli</b>: Karimova Aziza"
    assert out.splitlines()[1] == "qon tahlili"


def test_file_reply_without_name_is_unchanged() -> None:
    _lang_var.set("uz")
    out = file_reply(FileVerdict.REJECTED_OLD, "AMH")
    assert out.splitlines()[0] == "<b>⛔ 2 haftadan eski</b>"


def test_file_reply_escapes_html_specials_in_seen_description() -> None:
    reply = file_reply(FileVerdict.REJECTED_OLD, "A & B <test>")
    assert "&amp;" in reply
    assert "<test>" not in reply  # escaped, not passed through raw


def test_file_reply_escapes_duplicate_of_name() -> None:
    reply = file_reply(FileVerdict.REJECTED_DUPLICATE_FOREIGN, "", "A & B")
    assert "&amp;" in reply


def test_file_reply_never_names_a_girl_under_a_non_duplicate_verdict() -> None:
    # The VERDICT owns the name, not the truthiness of the trail field. A stray
    # `duplicate_of_name` (e.g. a future gate hoisted above the duplicate gate,
    # or an old snapshot) must NEVER print one girl's name on another girl's
    # unreadable file — «Не читается: Мария» in a topic operators read.
    _lang_var.set("uz")
    # lab-one §4.15: the silent verdicts have no line at all — asking for
    # one raises, and `file_reply` is never called for them (the seam checks
    # first). A BRAIN-WORDED verdict is spoken by Claude, so it has no template
    # line either — the KeyError is pinned by
    # `test_a_brain_worded_verdict_has_no_template_line`.
    for verdict in (v for v in FileVerdict if v not in _NO_TEMPLATE_LINE):
        out = file_reply(verdict, "", duplicate_of_name="Karimova Aziza")
        named = "Karimova Aziza" in out
        assert named is (verdict is FileVerdict.REJECTED_DUPLICATE_FOREIGN), (
            f"{verdict} must not carry the other girl's name"
        )


def test_status_line_has_uz_for_every_POSTABLE_verdict() -> None:
    _lang_var.set("uz")
    for v in (v for v in FileVerdict if v not in _NO_TEMPLATE_LINE):
        assert BoardTemplates.status_line(v)  # non-empty, no KeyError


def test_status_line_has_ru_for_every_POSTABLE_verdict() -> None:
    _lang_var.set("ru")
    for v in (v for v in FileVerdict if v not in _NO_TEMPLATE_LINE):
        assert BoardTemplates.status_line(v)


# ---- item 14: the manager's pseudonym on the card ---------------------------


def _card(send, snapshot, *, manager=None, dates=_NO_DATES) -> str:  # type: ignore[no-untyped-def]
    """The card's readable text — what a test used to read off the caption.

    T28/T30: the card renders in the language it is GIVEN. These tests all read
    the lab operator's Uzbek surface, so they say so here — a card that pinned a
    language itself would paint both of a lab's rooms the same."""
    return rich_text(
        build_rich_card(
            send,
            snapshot,
            manager=manager,
            dates=dates,
            photo_file_id=None,
            language="uz",
        )
    )


def test_the_manager_is_a_bold_node_not_a_bold_tag(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """Item 14 survives queue №10, in the only form a rich message has: the
    pseudonym is its own paragraph whose single child is a `RichTextBold`. A
    literal `<b>` would render as the four characters `<b>`."""
    send = make_lab_send(status="announced")
    snap = build_initial_snapshot(send.program, "X")

    tree = build_rich_card(send, snap, manager="Иван", photo_file_id=None)

    (bold,) = [
        node
        for block in tree.blocks or []
        if isinstance(getattr(block, "text", None), list)
        for node in block.text  # type: ignore[union-attr]
        if isinstance(node, RichTextBold) and node.text == "Иван"
    ]
    assert bold.text == "Иван"
    assert "<b>" not in rich_text(tree)


def test_a_pseudonym_with_angle_brackets_travels_verbatim(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """The HTML caption had to escape `<`/`&` at this boundary or a stray
    pseudonym could break the parse. A rich message carries text as DATA — no
    parse_mode, nothing to inject into — so the same pseudonym must arrive
    unchanged, neither escaped nor mangled."""
    send = make_lab_send(status="announced")
    snap = build_initial_snapshot(send.program, "X")

    card = _card(send, snap, manager="a<b>&")

    assert "a<b>&" in card
    assert "&amp;" not in card and "&lt;" not in card


def test_a_huge_pseudonym_no_longer_amputates_the_checklist(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """The 1024-unit CAPTION budget is gone with the caption, and so is the
    degrade it forced: an over-long pseudonym used to cost the operator the
    whole checklist (header + «✅ collected N» + the missing rows only). The
    rich card keeps every group — the one behaviour queue №10 improves for
    free, pinned so a future size limit is a deliberate choice, not a silent
    return of the amputation."""
    send = make_lab_send(program=LabProgram.SURROGATE_DONOR)
    snap = build_initial_snapshot(LabProgram.SURROGATE_DONOR, "X")

    tree = build_rich_card(send, snap, manager="Иван" * 500, photo_file_id=None)

    assert len(rich_groups(tree)) == 3
    assert len(rich_rows(tree)) == len(snap.slots)


# ---- F2-34+доп: visit/close date on the card header -------------------------


@pytest.mark.parametrize(
    ("status", "appointment", "closed", "came", "expected_fragment"),
    [
        # fix-3 §4.10 — every surface shows the date of the DEFINING FACT.
        ("announced", "2026-07-25", None, None, "25 iyul"),  # the planned day
        ("arrived", "2026-07-25", None, "2026-07-27", "27 iyul"),  # the came day
        ("no_show", "2026-07-20", "2026-07-23", None, "20 iyul"),  # the MISSED day
        ("cancelled", "2026-07-20", "2026-07-23", None, "23 iyul"),  # the cancel day
        # Post-work (test-analyzer gap 4): the cancel row's `cancelled` event
        # lookup came back empty — the header falls through to the planned day
        # instead of blanking (the docstring's «next-best known day» promise).
        ("cancelled", "2026-07-20", None, None, "20 iyul"),
    ],
)
def test_card_header_date_by_status(
    make_lab_send: Callable[..., LabSend],
    status: str,
    appointment: str,
    closed: str | None,
    came: str | None,
    expected_fragment: str,
) -> None:
    send = make_lab_send(
        status=status, appointment_date=date.fromisoformat(appointment)
    )
    snapshot = build_initial_snapshot(send.program, "X")
    card = _card(
        send,
        snapshot,
        dates=CardDates(
            closed_at=date.fromisoformat(closed) if closed else None,
            came_on=date.fromisoformat(came) if came else None,
        ),
    )
    assert expected_fragment in card


def test_an_arrived_card_falls_back_to_the_visit_day_until_the_came_day_is_known(
    make_lab_send: Callable[..., LabSend],
) -> None:
    # A came-date lookup that finds nothing (legacy row, event gap) must not
    # blank the header — it falls back down the same ladder.
    send = make_lab_send(status="arrived", appointment_date=date(2026, 7, 25))
    snapshot = build_initial_snapshot(send.program, "X")

    card = _card(send, snapshot)

    assert "25 iyul" in card


def test_a_collected_card_shows_the_day_the_collection_finished(
    make_lab_send: Callable[..., LabSend],
) -> None:
    # Owner in-session 2026-07-30: COLLECTED shows the last result's day — the
    # snapshot stamps it when the operator closes the panel.
    send = make_lab_send(status="arrived", appointment_date=date(2026, 7, 25))
    snapshot = build_initial_snapshot(send.program, "X").model_copy(
        update={
            "collected": True,
            "collected_at": datetime(2026, 7, 29, 20, 0, tzinfo=UTC),  # 30th in UZ
        }
    )

    card = _card(send, snapshot, dates=CardDates(came_on=date(2026, 7, 27)))

    assert "30 iyul" in card


def test_a_no_show_without_a_visit_date_still_shows_the_close_day(
    make_lab_send: Callable[..., LabSend],
) -> None:
    # `appointment_date` is nullable (legacy/test sends) — the close day is the
    # documented fallback, never a crash.
    send = make_lab_send(status="no_show", appointment_date=None)
    snapshot = build_initial_snapshot(send.program, "X")

    card = _card(send, snapshot, dates=CardDates(closed_at=date(2026, 7, 23)))

    assert "23 iyul" in card


def test_an_evening_no_show_press_shows_the_missed_day_on_both_surfaces(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """fix-3 §4.10: she was due on the 30th, the lab pressed «Не пришла» on the
    31st. Both the lab board and the manager's card name the MISSED day — the
    press day is bookkeeping, not the fact."""
    missed, pressed = date(2026, 7, 30), date(2026, 7, 31)
    send = make_lab_send(status="no_show", appointment_date=missed)
    snapshot = build_initial_snapshot(send.program, "X")

    board = _card(send, snapshot, dates=CardDates(closed_at=pressed))
    manager = build_analyses_lines(
        AnalysesState(
            kind=TrackBStageKind.CLOSED_NEGATIVE,
            appointment_date=missed,
            closed_at=pressed,
            closed_reason_code=ReasonCode.LAB_NO_SHOW.value,
        ),
        today=pressed,
    )

    assert "30 iyul" in board
    assert "31" not in board.splitlines()[0]
    assert "30" in manager[0].text


def test_header_fallback_date_is_tashkent_not_utc(
    make_lab_send: Callable[..., LabSend],
) -> None:
    # timezone.md #1: an early-morning Tashkent send (02:00 = 21:00 UTC the
    # PREVIOUS day) must show the manager's business day, not the UTC day.
    send = make_lab_send(status="announced", appointment_date=None).model_copy(
        update={"created_at": datetime(2026, 6, 11, 21, 0, tzinfo=UTC)}
    )
    snapshot = build_initial_snapshot(LabProgram.SURROGATE, None)
    header = _card(send, snapshot).splitlines()[0]
    assert "12" in header  # 2026-06-12 in Tashkent
    assert "11" not in header


def test_missing_follicle_count_uz_bolds_only_the_summary_clause() -> None:
    # F2-50's ONE exception: only the clause before the em dash bolds; the
    # "ask the uzist" explanation stays plain (a fully-bold line passes the
    # generic bold test but violates the owner's rule — pin the split).
    _lang_var.set("uz")
    line = BoardTemplates.status_line(FileVerdict.MISSING_FOLLICLE_COUNT)
    head, sep, tail = line.partition(" — ")
    assert sep, "UZ variant must carry the em-dash split"
    assert head.endswith("</b>")
    assert "<b>" not in tail and "</b>" not in tail


def test_header_closed_status_without_close_date_falls_back_to_created_day(
    make_lab_send: Callable[..., LabSend],
) -> None:
    # A NO_SHOW/CANCELLED send whose closed_at lookup returns None (data gap)
    # falls back to the Tashkent created day — never crashes, never UTC.
    send = make_lab_send(status="no_show", appointment_date=None).model_copy(
        update={"created_at": datetime(2026, 6, 11, 21, 0, tzinfo=UTC)}
    )
    snapshot = build_initial_snapshot(LabProgram.SURROGATE, None)
    header = _card(send, snapshot).splitlines()[0]
    assert "12" in header  # 2026-06-12 in Tashkent
    assert "11" not in header


def test_fixed_outcome_reply_templates_are_html_safe() -> None:
    # F2-50 moved _post_outcome_reply to parse_mode=HTML — the 4 fixed literal
    # callers may carry deliberate well-formed <b> tags (the bold status
    # lines) but never a raw &/</> outside them (it would 400 in production).
    for lang in ("ru", "uz"):
        _lang_var.set(lang)
        for text in (BoardTemplates.dead_letter_line(),):
            assert text.count("<b>") == text.count("</b>"), (lang, text)
            residue = text.replace("<b>", "").replace("</b>", "")
            assert _html.escape(residue, quote=False) == residue, (lang, text)
