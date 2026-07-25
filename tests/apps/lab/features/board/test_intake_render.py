import html as _html
from collections.abc import Callable
from datetime import UTC, date, datetime

import pytest

from apps.lab.features.board.intake_render import card_caption, file_reply
from apps.lab.features.board.templates import BoardTemplates
from apps.lab.models.enums import FileVerdict, LabProgram
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import build_initial_snapshot
from libs.core.i18n import _lang_var


def test_file_reply_two_lines_uz() -> None:
    _lang_var.set("uz")
    out = file_reply(FileVerdict.ACCEPTED, "AMH, gormonlar")
    assert "AMH, gormonlar" in out
    assert out.splitlines()[0] == BoardTemplates.status_line(FileVerdict.ACCEPTED)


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
    out = file_reply(FileVerdict.ACCEPTED, "AMH")
    assert out.splitlines()[0] == "<b>🟢 Qabul qilindi</b>"


def test_file_reply_escapes_html_specials_in_seen_description() -> None:
    reply = file_reply(FileVerdict.ACCEPTED, "A & B <test>")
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
    for verdict in FileVerdict:
        out = file_reply(verdict, "", duplicate_of_name="Karimova Aziza")
        named = "Karimova Aziza" in out
        assert named is (verdict is FileVerdict.REJECTED_DUPLICATE_FOREIGN), (
            f"{verdict} must not carry the other girl's name"
        )


def test_status_line_has_uz_for_every_verdict() -> None:
    _lang_var.set("uz")
    for v in FileVerdict:
        assert BoardTemplates.status_line(v)  # non-empty, no KeyError


def test_status_line_has_ru_for_every_verdict() -> None:
    _lang_var.set("ru")
    for v in FileVerdict:
        assert BoardTemplates.status_line(v)


# ---- item 14: manager bold on the card (card → HTML) -----------------------


def test_card_caption_renders_bold_pseudonym_html(
    make_lab_send: Callable[..., LabSend],
) -> None:
    send = make_lab_send(status="announced")
    snap = build_initial_snapshot(send.program, "X")
    cap = card_caption(send, snap, expanded=False, manager="Иван")
    assert "<b>Иван</b>" in cap


def test_card_caption_escapes_manager_angle(
    make_lab_send: Callable[..., LabSend],
) -> None:
    # A pseudonym with <, >, & must be HTML-escaped at the embedding boundary —
    # only OUR <b> tag survives (no raw injection).
    send = make_lab_send(status="announced")
    snap = build_initial_snapshot(send.program, "X")
    cap = card_caption(send, snap, expanded=False, manager="a<b>&")
    assert "a&lt;b&gt;&amp;" in cap
    assert "a<b>" not in cap  # the raw (unescaped) pseudonym never appears


def test_card_caption_escapes_note_angle(
    make_lab_send: Callable[..., LabSend],
) -> None:
    # The producer's free-text note is the OTHER user field on the HTML caption:
    # a literal <, >, & must be escaped, or post_card_photo 400s on create and
    # every later repaint silently no-ops (edit errors are suppressed by design).
    send = make_lab_send(status="announced", note_uz="a<b>&")
    snap = build_initial_snapshot(send.program, "X")
    cap = card_caption(send, snap, expanded=False, manager=None)
    assert "a&lt;b&gt;&amp;" in cap
    assert "a<b>" not in cap  # the raw (unescaped) note never appears


def test_card_caption_degrade_is_html(
    make_lab_send: Callable[..., LabSend],
) -> None:
    # An over-budget note degrades to the header + «✅ collected N» + missing ⬜
    # lines; the header (F2-60's ONE date-carrying line) survives every degrade
    # — only the note + manager line drop, and only the header stays bold (C2).
    send = make_lab_send(program=LabProgram.SURROGATE_DONOR, note_uz="N" * 900)
    snap = build_initial_snapshot(LabProgram.SURROGATE_DONOR, "X")
    snap = snap.model_copy(
        update={
            "slots": [
                snap.slots[0].model_copy(update={"filled": True}),
                *snap.slots[1:],
            ]
        }
    )
    cap = card_caption(send, snap, expanded=True, manager="Иван")
    assert BoardTemplates.collected_short(1) in cap
    assert cap.count("<b>") == 1  # only the header stays bold


# ---- F2-60: shared bold-header/blank-line/3-block layout -------------------


def test_card_caption_expanded_has_three_blank_separated_blocks(
    make_lab_send: Callable[..., LabSend],
) -> None:
    send = make_lab_send()
    snapshot = build_initial_snapshot(LabProgram.DONOR, "Sartbayeva Uljan")
    caption = card_caption(send, snapshot, expanded=True, manager="Aziza")
    # header / blank / status / blank / analyses / blank / ultrasound / blank / anketa
    assert caption.count("\n\n") == 4
    assert "<b>" in caption  # the header is bold


def test_card_caption_collapsed_has_no_blank_line_after_status(
    make_lab_send: Callable[..., LabSend],
) -> None:
    send = make_lab_send()
    snapshot = build_initial_snapshot(LabProgram.DONOR, "Sartbayeva Uljan")
    caption = card_caption(send, snapshot, expanded=False, manager="Aziza")
    assert caption.count("\n\n") == 1  # header / blank / status only


# ---- F2-34+доп: visit/close date on the card header -------------------------


@pytest.mark.parametrize(
    ("status", "appointment", "closed", "expected_fragment"),
    [
        ("arrived", "2026-07-25", None, "25 iyul"),  # live -> visit date
        ("no_show", "2026-07-20", "2026-07-23", "23 iyul"),  # closed -> close date
    ],
)
def test_card_header_date_by_status(
    make_lab_send: Callable[..., LabSend],
    status: str,
    appointment: str,
    closed: str | None,
    expected_fragment: str,
) -> None:
    send = make_lab_send(
        status=status, appointment_date=date.fromisoformat(appointment)
    )
    snapshot = build_initial_snapshot(send.program, "X")
    closed_at = date.fromisoformat(closed) if closed else None
    caption = card_caption(
        send, snapshot, expanded=False, manager=None, closed_at=closed_at
    )
    assert expected_fragment in caption


def test_header_fallback_date_is_tashkent_not_utc(
    make_lab_send: Callable[..., LabSend],
) -> None:
    # timezone.md #1: an early-morning Tashkent send (02:00 = 21:00 UTC the
    # PREVIOUS day) must show the manager's business day, not the UTC day.
    send = make_lab_send(status="announced", appointment_date=None).model_copy(
        update={"created_at": datetime(2026, 6, 11, 21, 0, tzinfo=UTC)}
    )
    snapshot = build_initial_snapshot(LabProgram.SURROGATE, None)
    header = card_caption(send, snapshot, expanded=False, manager=None).splitlines()[0]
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
    header = card_caption(send, snapshot, expanded=False, manager=None).splitlines()[0]
    assert "12" in header  # 2026-06-12 in Tashkent
    assert "11" not in header


def test_fixed_outcome_reply_templates_are_html_safe() -> None:
    # F2-50 moved _post_outcome_reply to parse_mode=HTML — the 4 fixed literal
    # callers may carry deliberate well-formed <b> tags (the bold status
    # lines) but never a raw &/</> outside them (it would 400 in production).
    for lang in ("ru", "uz"):
        _lang_var.set(lang)
        for text in (
            BoardTemplates.could_not_process(),
            BoardTemplates.download_retrying(),
            BoardTemplates.dead_letter_line(),
            BoardTemplates.queued_line(),
        ):
            assert text.count("<b>") == text.count("</b>"), (lang, text)
            residue = text.replace("<b>", "").replace("</b>", "")
            assert _html.escape(residue, quote=False) == residue, (lang, text)
