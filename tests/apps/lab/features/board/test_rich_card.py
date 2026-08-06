"""The checklist card as a rich message — the layout the owner accepted.

Live probes 4497–4506 on 2026-08-04, then the T10 edit-survivability probe on
2026-08-06. These pin the SHAPE of the tree `build_rich_card` produces; the
WORDING each zone carries is `test_card_zones.py`'s job, and the two must not
duplicate each other.
"""

from __future__ import annotations

from collections.abc import Callable

from aiogram.types import (
    InputRichBlockDetails,
    InputRichBlockParagraph,
    InputRichBlockPhoto,
    RichTextBold,
)

from apps.lab.features.board.intake_render import card_state_zone, header_line
from apps.lab.features.board.rich_card import build_rich_card, group_titles
from apps.lab.models.enums import LabProgram
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import LabSnapshot, build_initial_snapshot
from libs.core.i18n import _lang_var
from tests.apps.lab.conftest import rich_groups, rich_rows, rich_text

_PHOTO = "AgACAgIAAxkBAAI-passport"


def _snap(
    program: LabProgram = LabProgram.SURROGATE, *, filled: int = 0
) -> LabSnapshot:
    snap = build_initial_snapshot(program, "KARIMOVA AZIZA")
    return snap.model_copy(
        update={
            "slots": [
                s.model_copy(update={"filled": i < filled})
                for i, s in enumerate(snap.slots)
            ]
        }
    )


def test_the_three_groups_are_collapsed_details(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """The checklist is three `details` blocks, all CLOSED, titled «Tahlillar» /
    «UZI» / «Anketa» — and NO counts in the titles («не надо писать сколько
    осталось»)."""
    _lang_var.set("uz")
    tree = build_rich_card(
        make_lab_send(status="arrived"), _snap(), manager=None, photo_file_id=None
    )

    details = [b for b in tree.blocks or [] if isinstance(b, InputRichBlockDetails)]
    assert [d.summary for d in details] == list(group_titles())
    assert all(d.is_open is False for d in details)
    assert not any(char.isdigit() for d in details for char in str(d.summary))


def test_rows_are_native_checkboxes(make_lab_send: Callable[..., LabSend]) -> None:
    """The typed ✅/⬜ glyphs are gone: each row is a list item with a real
    checkbox whose state IS the slot's."""
    _lang_var.set("uz")
    snap = _snap(filled=3)

    tree = build_rich_card(
        make_lab_send(status="arrived"), snap, manager=None, photo_file_id=None
    )

    rows = rich_rows(tree)
    assert len(rows) == len(snap.slots)
    assert [checked for _name, checked in rows].count(True) == 3
    # The state is the CHECKBOX, never a typed glyph in the row's own words.
    # (The card still types ⬜ — in the progress bar, which is not a row.)
    assert not any("✅" in name or "⬜" in name for name, _checked in rows)


def test_the_passport_photo_is_the_first_block(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """It renders as the message's top image — the owner accepted that on probe
    4504, and only the FIRST position gives it."""
    tree = build_rich_card(
        make_lab_send(status="arrived"), _snap(), manager=None, photo_file_id=_PHOTO
    )

    blocks = tree.blocks or []
    first = blocks[0]
    assert isinstance(first, InputRichBlockPhoto)
    assert first.photo.media == _PHOTO


def test_a_card_with_no_usable_photo_starts_at_the_header(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """A passport stored under a DOCUMENT id cannot ride `InputRichBlockPhoto`,
    so the caller passes None and the card opens on its header instead of
    failing the send (queue №3's rule)."""
    send = make_lab_send(status="arrived")
    snap = _snap()

    tree = build_rich_card(send, snap, manager=None, photo_file_id=None)

    assert not any(isinstance(b, InputRichBlockPhoto) for b in tree.blocks or [])
    assert (tree.blocks or [])[0] == InputRichBlockParagraph(
        text=header_line(send, snap)
    )


def test_the_counter_is_bold_not_code(make_lab_send: Callable[..., LabSend]) -> None:
    """`code` renders tap-to-copy, which the owner rejected on probe 4506. The
    counter must be a bold NODE beside the bar, in the same paragraph."""
    _lang_var.set("uz")
    send = make_lab_send(status="arrived")
    snap = _snap(filled=4)
    _bar, counter, _state = card_state_zone(send, snap)

    tree = build_rich_card(send, snap, manager=None, photo_file_id=None)

    nodes = [
        node
        for block in tree.blocks or []
        if isinstance(block, InputRichBlockParagraph) and isinstance(block.text, list)
        for node in block.text
    ]
    assert RichTextBold(text=counter) in nodes
    assert "code" not in tree.model_dump_json()


def test_the_manager_is_bold_and_last_before_the_checklist(
    make_lab_send: Callable[..., LabSend],
) -> None:
    _lang_var.set("uz")
    tree = build_rich_card(
        make_lab_send(status="arrived"), _snap(), manager="Дана", photo_file_id=None
    )

    zones = [b for b in tree.blocks or [] if not isinstance(b, InputRichBlockDetails)]
    assert zones[-1] == InputRichBlockParagraph(text=[RichTextBold(text="Дана")])


def test_a_group_with_no_slots_is_omitted_not_rendered_empty(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """`checklist_blocks` omitted an empty block rather than leaving a stray
    blank; the groups inherit that rule. Every live panel happens to fill all
    three today, so the rule is proven on a snapshot that does not — which is
    exactly the case a future panel edit would hit."""
    _lang_var.set("uz")
    snap = _snap()
    analyses_only = snap.model_copy(
        update={"slots": [s for s in snap.slots if s.panel_item == "cbc_esr"]}
    )

    tree = build_rich_card(
        make_lab_send(status="arrived"), analyses_only, manager=None, photo_file_id=None
    )

    assert rich_groups(tree) == [group_titles()[0]]


def test_the_wording_and_zone_order_are_unchanged(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """The zones say exactly what `intake_render` says they say, in order:
    header · bar+counter · state · manager. This is the guarantee the owner was
    given — queue №10 changed the CONTAINER, not a single word."""
    _lang_var.set("uz")
    send = make_lab_send(status="arrived")
    snap = _snap(filled=4)
    bar, counter, state = card_state_zone(send, snap)

    tree = build_rich_card(send, snap, manager="Дана", photo_file_id=_PHOTO)

    zones = [b for b in tree.blocks or [] if not isinstance(b, InputRichBlockDetails)]
    assert zones[0] == InputRichBlockPhoto(photo=zones[0].photo)  # type: ignore[union-attr]
    assert zones[1] == InputRichBlockParagraph(text=header_line(send, snap))
    assert zones[2] == InputRichBlockParagraph(
        text=[f"{bar}  ", RichTextBold(text=counter)]
    )
    assert zones[3] == InputRichBlockParagraph(text=state)
    assert zones[4] == InputRichBlockParagraph(text=[RichTextBold(text="Дана")])
    assert len(zones) == 5


def test_a_terminal_card_drops_the_bar_and_keeps_one_state_line(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """A closed round shows no bar (the collection is over) — the caption's rule,
    carried over: the bar paragraph is absent, not empty."""
    _lang_var.set("uz")
    send = make_lab_send(status="no_show")

    tree = build_rich_card(send, _snap(), manager=None, photo_file_id=None)

    zones = [b for b in tree.blocks or [] if not isinstance(b, InputRichBlockDetails)]
    assert len(zones) == 2  # header + the one state line
    assert "🟩" not in rich_text(tree) and "⬜" not in rich_text(tree)


def test_the_card_renders_in_the_room_it_is_told_about(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """T28/T30: the ROOM decides, and the card obeys the language it is GIVEN.

    Was: the card pinned Uzbek itself, so a manager's Russian context could not
    leak in. That guarantee now belongs to the caller — and it has to, because
    the same card is painted into a Uzbek room and a Russian one, and a card
    that re-pinned its own language would paint both the same (T30 caught
    exactly that: two rooms, one language)."""
    _lang_var.set("ru")  # a manager's ambient context

    tree = build_rich_card(
        make_lab_send(status="arrived"),
        _snap(),
        manager=None,
        photo_file_id=None,
        language="uz",  # …but this card is going into the Uzbek room
    )

    _lang_var.set("uz")
    assert rich_groups(tree) == list(group_titles())


def test_the_card_leaves_the_language_alone_when_not_told(
    make_lab_send: Callable[..., LabSend],
) -> None:
    # No language means «keep the caller's» — a default would silently overrule
    # the room the copy is being painted into.
    _lang_var.set("ru")
    build_rich_card(
        make_lab_send(status="arrived"), _snap(), manager=None, photo_file_id=None
    )
    assert _lang_var.get() == "ru"
