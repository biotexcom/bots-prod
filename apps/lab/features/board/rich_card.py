"""The checklist card as a RICH message — the accepted layout (queue №10).

Owner, live probes 4497–4506 on 2026-08-04. What changed from the HTML caption
`intake_render.card_caption` built:
- the three checklist groups become three `InputRichBlockDetails`, COLLAPSED,
  titled «Tahlillar» / «UZI» / «Anketa» — **no counts in the titles** («не надо
  писать сколько осталось»). A group with no slots is OMITTED, exactly as
  `checklist_blocks` already omits it;
- their rows become NATIVE checkboxes (`has_checkbox` / `is_checked`), so the
  typed ✅/⬜ glyphs go away;
- the passport photo is the FIRST block, which renders as the message's top
  image (he accepted this after probe 4504);
- the counter is **BOLD**, never `code` — code renders tap-to-copy, which he
  rejected;
- the [📋 Ro'yxat] toggle is gone: the CLIENT expands now, not the bot.

Zone WORDING and zone ORDER are otherwise UNCHANGED — the header, the 8-cell
bar, the dated state line and the manager are the same strings `intake_render`
produces (this module calls its three zone seams rather than re-deriving them),
and `test_rich_card.py` pins the layout those seams land in.

`is_open=False` is INPUT-ONLY: Telegram accepts it and never echoes it back
(proven live at T10, 2026-08-06). That is why every repaint re-sends the whole
tree — the collapse preference travels with each edit rather than being stored
by us.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiogram.types import (
    InputMediaPhoto,
    InputRichBlockDetails,
    InputRichBlockList,
    InputRichBlockListItem,
    InputRichBlockParagraph,
    InputRichBlockPhoto,
    InputRichBlockUnion,
    InputRichMessage,
    RichTextBold,
)

from apps.lab.features.board.card_dates import NO_CARD_DATES, CardDates
from apps.lab.features.board.intake_render import (
    card_state_zone,
    checklist_groups,
    header_line,
)
from apps.lab.features.board.render import force_lang
from apps.lab.features.board.templates import BoardTemplates
from libs.rooms.models import RoomLanguage

if TYPE_CHECKING:
    from apps.lab.models.send import LabSend
    from apps.lab.models.snapshot import LabSnapshot


def _group_block(
    title: str, rows: tuple[tuple[str, bool], ...]
) -> InputRichBlockDetails:
    """One collapsed group — its rows are native checkboxes, not glyphs."""
    return InputRichBlockDetails(
        summary=title,
        is_open=False,
        blocks=[
            InputRichBlockList(
                items=[
                    InputRichBlockListItem(
                        blocks=[InputRichBlockParagraph(text=name)],
                        has_checkbox=True,
                        is_checked=filled,
                    )
                    for name, filled in rows
                ]
            )
        ],
    )


def build_rich_card(
    send: LabSend,
    snapshot: LabSnapshot,
    *,
    manager: str | None,
    dates: CardDates = NO_CARD_DATES,
    photo_file_id: str | None,
    language: RoomLanguage | None = None,
) -> InputRichMessage:
    """The whole card as blocks. PURE — no I/O, no bot.

    `photo_file_id` is already KIND-RESOLVED by the caller: a passport stored
    under a DOCUMENT id may not ride `InputRichBlockPhoto` (it takes an
    `InputMediaPhoto`), so it arrives as None and the card simply has no top
    image — the same rule bug №1 established.

    T28: the LANGUAGE is a parameter, not a pin. The same card is painted
    into every room of the lab, and each copy is built under its own room's
    language — which is exactly what T31 iterates."""
    # None means «keep the caller's» — a DEFAULT here would silently
    # overrule the room this copy is being painted into, which is exactly
    # what it did when the parameter was introduced with one (T30 caught it:
    # both rooms' cards came out in the same language).
    if language is not None:
        force_lang(language)
    blocks: list[InputRichBlockUnion] = []
    if photo_file_id is not None:
        blocks.append(InputRichBlockPhoto(photo=InputMediaPhoto(media=photo_file_id)))
    blocks.append(
        InputRichBlockParagraph(text=header_line(send, snapshot, dates=dates))
    )
    bar, counter, state = card_state_zone(send, snapshot, dates=dates)
    if bar:
        # The counter is a BOLD node beside the bar — never `code`, which
        # renders tap-to-copy (owner rejected it on probe 4506).
        blocks.append(
            InputRichBlockParagraph(text=[f"{bar}  ", RichTextBold(text=counter)])
        )
    blocks.append(InputRichBlockParagraph(text=state))
    if manager:
        blocks.append(InputRichBlockParagraph(text=[RichTextBold(text=manager)]))
    blocks.extend(
        _group_block(title, rows) for title, rows in checklist_groups(snapshot)
    )
    return InputRichMessage(blocks=blocks)


def group_titles() -> tuple[str, str, str]:
    """The three group headings, in render order — no counts (owner's rule)."""
    return (
        BoardTemplates.group_analyses(),
        BoardTemplates.group_ultrasound(),
        BoardTemplates.group_anketa(),
    )
