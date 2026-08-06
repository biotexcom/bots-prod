"""The identity confrontation as ONE rich message — the ACCEPTED layout.

Queue №3 is the single source: the owner iterated ~20 probes with us on
2026-08-04 until this shape, and the old one (an unlabeled photo plus a dense
paragraph) was rejected with «фото указана на кого?». Nothing here is a
judgement call — that is the point. The LAYOUT is code; the brain keeps only the
duty to CALL the tool (C20).

The shape:
    Прочитал паспорт: **ИМЯ**.          ← name is the ONLY bold node
    Похожих девушек две:                ← count in WORDS, its own paragraph
    ▸ 1. Гулнора                        ← collapsed details, summary PLAIN
        Совпадает: номер паспорта
        [her passport photo]
    ▸ 2. Муслима
        Совпадает: 998 90 000 03 03
    [1] [2]            ← blue, five per row
    [✖️ Совпадений нет] ← always its own last row
Nothing follows the last candidate: no how-to-answer line, no summary.

This module is PURE — no I/O, no repo, no bot. The caller resolves the photo
kind before building (`photo_file_id` is None unless `resolve_kind(...)` said
"photo"), because `InputRichBlockPhoto` takes an `InputMediaPhoto` and a
document-stored passport would crash the send exactly like bug №1.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputMediaPhoto,
    InputRichBlockDetails,
    InputRichBlockParagraph,
    InputRichBlockPhoto,
    InputRichBlockUnion,
    InputRichMessage,
    RichTextBold,
)

from apps.potential.features.potential_pipeline.callbacks import IdentityAnswerCb
from apps.potential.features.potential_pipeline.templates import (
    identity_confrontation as tpl,
)
from libs.telegram.colored_button import styled_button

if TYPE_CHECKING:
    from collections.abc import Sequence

    from apps.potential.models.identity import MatchKey

# Telegram lays five inline buttons across a row comfortably; the search cap is
# ten (queue №5), so the numbers occupy at most two rows and «✖️ Совпадений нет»
# always gets a third of its own.
_BUTTONS_PER_ROW = 5


@dataclass(frozen=True, slots=True)
class ConfrontationCandidate:
    """One girl the search found, ready to render.

    `photo_file_id` is already KIND-RESOLVED: the caller passes it only when the
    stored id really is a photo id, so this module never has to guess and a
    document-stored passport simply shows no picture instead of crashing."""

    number: int  # 1-based — what the button says and the summary shows
    contact_id: int
    name: str | None
    matched_on: tuple[MatchKey, ...]
    matched_phone: str | None = None
    dob: date | None = None
    photo_file_id: str | None = None


def matched_line(candidate: ConfrontationCandidate) -> str:
    """The «Совпадает: …» line, by the owner's wording rule (C20).

    The rule is fully mechanical, which is why it lives in code:
    - what the SHOWN photo proves is NAMED as a bare field — «номер паспорта»,
      «день рождения». Printing the value beside the picture that shows it is
      the noise the owner cut.
    - what no photo can show is PRINTED as its raw value with NO label — a phone
      is always digits, never «телефон: …».
    - with no photo in this block, a date has nothing proving it, so it prints as
      its value too.
    - the passport NUMBER is never printed either way: the only number we hold is
      the one the manager just sent, so showing it tells her nothing and would
      read as if it were the candidate's own.
    Her NAME never appears here — the search does not match on names, and she
    reads it in the summary above.
    """
    shown_photo = candidate.photo_file_id is not None
    parts: list[str] = []
    for key in candidate.matched_on:
        if key == "passport_no":
            parts.append(tpl.ConfrontationTemplates.field_passport_no())
        elif key == "dob":
            parts.append(
                tpl.ConfrontationTemplates.field_dob()
                if shown_photo
                else _format_dob(candidate.dob)
            )
        elif candidate.matched_phone:
            parts.append(candidate.matched_phone)
    body = ", ".join(p for p in parts if p)
    return tpl.ConfrontationTemplates.matched_prefix() + body


def _format_dob(dob: date | None) -> str:
    """The raw date the owner's accepted example prints — «19.07.2001»."""
    return dob.strftime("%d.%m.%Y") if dob is not None else ""


def _summary(candidate: ConfrontationCandidate) -> str:
    """«N. Имя» — PLAIN text: no bold, no trash glyph, no card id (queue §3)."""
    name = candidate.name or tpl.ConfrontationTemplates.unknown_name()
    return f"{candidate.number}. {name}"


def _candidate_block(candidate: ConfrontationCandidate) -> InputRichBlockDetails:
    # `list` is invariant and aiogram's block union has 20+ members, so the
    # local list is typed as the union itself rather than the two shapes we
    # actually put in it.
    blocks: list[InputRichBlockUnion] = [
        InputRichBlockParagraph(text=matched_line(candidate))
    ]
    if candidate.photo_file_id is not None:
        blocks.append(
            InputRichBlockPhoto(photo=InputMediaPhoto(media=candidate.photo_file_id))
        )
    # COLLAPSED is `is_open=False` — there is no `is_collapsed` field.
    return InputRichBlockDetails(
        summary=_summary(candidate), is_open=False, blocks=blocks
    )


def _keyboard(candidates: Sequence[ConfrontationCandidate]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    numbers = [
        styled_button(
            str(c.number),
            IdentityAnswerCb(act="pick", cid=c.contact_id).pack(),
            style="primary",
        )
        for c in candidates
    ]
    for start in range(0, len(numbers), _BUTTONS_PER_ROW):
        rows.append(numbers[start : start + _BUTTONS_PER_ROW])
    # ALWAYS its own last row — it answers about every candidate at once, so it
    # must never sit beside a single number.
    rows.append(
        [
            styled_button(
                tpl.ConfrontationTemplates.btn_no_match(),
                IdentityAnswerCb(act="none", cid=0).pack(),
                style="primary",
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_identity_confrontation(
    *, passport_name: str, candidates: Sequence[ConfrontationCandidate]
) -> tuple[InputRichMessage, InlineKeyboardMarkup]:
    """Build the whole confrontation: the message and its keyboard.

    `candidates` must already be numbered 1..N in the order they are shown."""
    blocks: list[InputRichBlockUnion] = [
        InputRichBlockParagraph(
            text=[
                tpl.ConfrontationTemplates.read_passport_prefix(),
                # Bold is a NODE — an HTML tag would render literally here.
                RichTextBold(text=passport_name),
                tpl.ConfrontationTemplates.read_passport_suffix(),
            ]
        ),
        InputRichBlockParagraph(
            text=tpl.ConfrontationTemplates.similar_count(len(candidates))
        ),
        *(_candidate_block(c) for c in candidates),
    ]
    return InputRichMessage(blocks=blocks), _keyboard(candidates)
