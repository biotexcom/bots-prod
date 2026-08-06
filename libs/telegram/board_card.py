"""The ONE forum-card geometry core (f8c row 31, extracted byte-identical from the
lab + doctor board renders). Shared: the supergroup jump-link math, the
surname+initials short name, the title compose/clamp, the topic-jump button flip
(🟢 URL / 🔵 callback), the `[toggle, topic]` row assembly (DOCTOR-only since
queue №10 — the lab card lost its toggle), and the two program
maps (custom-emoji topic icons + the program emoji). Divergences STAY per surface
(the lab's per-room `force_lang` vs the doctor's force_ru; status/verdict glyphs;
base_caption/board_caption; the lab's
total enum lookup vs the doctor's unknown→🩺 fallback) — apps IMPORT this core and
keep their own public function names, so no consumer repoints are needed."""

from __future__ import annotations

import html as _html
from typing import Literal

from aiogram.types import InlineKeyboardButton

from libs.telegram.colored_button import styled_button

SUPERGROUP_OFFSET = 10**12
TITLE_MAX = 128  # createForumTopic name limit

# Topic-icon custom-emoji ids by program (live-probed 2026-07-07 via
# getForumTopicIconStickers; 👑 for сурмама+донор, ф4 §4.6-4). Keyed by the
# program string literal — a `StrEnum` member hashes equal to its str value, so
# the lab's `LabProgram`-keyed lookup resolves against these str keys.
PROGRAM_TOPIC_ICON: dict[str, str] = {
    "surrogate": "5386609083400856174",  # 🤰
    "surrogate_donor": "5357107601584693888",  # 👑
    "donor": "5377675010259297233",  # 👶
}

# The program emoji (🤰 surrogate · 👑 both · 👶 donor). The lab looks up total
# over its enum; the doctor falls back to 🩺 for an unknown string — each surface
# keeps that divergence around this shared map.
PROGRAM_EMOJI: dict[str, str] = {
    "surrogate": "🤰",
    "surrogate_donor": "👑",
    "donor": "👶",
}


def jump_link(group_id: int, thread_id: int) -> str:
    """Deep link into a private-supergroup topic (members only)."""
    internal = abs(group_id) - SUPERGROUP_OFFSET
    return f"https://t.me/c/{internal}/{thread_id}"


def short_name(full: str) -> str:
    """`Rahmonova Oygul Anvarovna` → `Rahmonova O.A.` (surname + initials); a
    single token is returned as-is."""
    surname, *rest = full.split()
    if not rest:
        return full
    initials = "".join(f"{token[0].upper()}." for token in rest)
    return f"{surname} {initials}"


def compose_topic_title(glyph: str, name: str, manager: str | None) -> str:
    """`{glyph} {name} (Manager)`, clamped to the 128-char createForumTopic limit.
    No manager → no parenthetical. The glyph + name are the caller's (status vs
    verdict glyphs, passport vs date name diverge per surface)."""
    title = f"{glyph} {name}"
    if manager:
        title = f"{title} ({manager})"
    return title[:TITLE_MAX]


def topic_jump_button(
    label: str, *, jump_url: str | None, callback_data: str | None = None
) -> InlineKeyboardButton:
    """The topic-jump button: 🟢 URL straight into the live topic when known, else
    🔵 callback that (re)creates it and repaints the card (design §4.10).

    `callback_data` is OPTIONAL since T30: the LAB's topic exists in every room
    from the moment a send's surfaces are ensured, so its button is always the
    green URL and a create-on-press callback would be offering a SECOND topic.
    The doctor still passes one — its topics are created on demand.

    Both absent is a bug, not a degraded button: a jump button with nowhere to
    jump and nothing to press would sit on the card doing nothing.
    """
    if jump_url is not None:
        return styled_button(label, url=jump_url, style="success")
    if callback_data is None:
        msg = f"topic_jump_button({label!r}) has neither a url nor a callback"
        raise ValueError(msg)
    return styled_button(label, callback_data, style="primary")


def card_button_rows(
    toggle: InlineKeyboardButton,
    topic: InlineKeyboardButton | None,
    *,
    place: Literal["board", "topic"],
) -> list[list[InlineKeyboardButton]]:
    """The doctor card's row assembly: the pinned topic card shows the [toggle]
    only (the card already lives inside the topic); a board card shows
    [toggle, topic].

    Shared with the lab until queue №10 turned the lab card into a rich message
    whose groups the client expands — that card has no toggle to place, so it
    builds its rows itself (`apps/lab/features/board/render.py`)."""
    if place == "topic" or topic is None:
        return [[toggle]]
    return [[toggle, topic]]


def bold_card_header(name: str, date_str: str = "") -> str:
    """The card's ONE header line: bold `{name} {date}` — F2-60. `name` is the
    surname+initials form (`short_name`) or — no passport name yet — a
    formatted fallback date; `date_str` is the caller's chosen date (the
    doctor's dispatch date). An EMPTY `date_str` renders the name alone: the
    lab card moved its date into the state line (fix-3 §4.17), and a trailing
    space inside the bold tag is not a header."""
    return f"<b>{_html.escape(f'{name} {date_str}' if date_str else name)}</b>"


def compose_card_body(*, header: str, status: str, blocks: tuple[str, ...]) -> str:
    """The shared F2-60 layout: header, blank line, status, blank line, then
    each block separated by a blank line. Collapsed (`blocks=()`) stops after
    status. `header`/`status` arrive pre-escaped/pre-composed — this function
    is pure layout, no escaping of its own beyond `bold_card_header`'s."""
    return "\n\n".join((header, status, *blocks))
