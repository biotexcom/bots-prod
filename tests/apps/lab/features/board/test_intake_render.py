from collections.abc import Callable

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
    assert line == "⛔ Boshqa qizning fayli"


def test_file_reply_names_the_other_girl_uz() -> None:
    _lang_var.set("uz")
    out = file_reply(
        FileVerdict.REJECTED_DUPLICATE_FOREIGN,
        "qon tahlili",
        duplicate_of_name="Karimova Aziza",
    )
    assert out.splitlines()[0] == "⛔ Boshqa qizning fayli: Karimova Aziza"
    assert out.splitlines()[1] == "qon tahlili"


def test_file_reply_without_name_is_unchanged() -> None:
    _lang_var.set("uz")
    out = file_reply(FileVerdict.ACCEPTED, "AMH")
    assert out.splitlines()[0] == "🟢 Qabul qilindi"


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
    # An over-budget note degrades to «✅ collected N» + missing ⬜ lines; the
    # result must stay HTML-valid (no stray tags from the dropped note, C2).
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
    assert cap.startswith(BoardTemplates.collected_short(1))
    assert "<" not in cap  # degrade drops the note + manager line — no tags left
