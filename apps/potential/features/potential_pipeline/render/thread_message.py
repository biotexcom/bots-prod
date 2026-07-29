"""The thread message — the ONE surface of a conversation (fix-2 §4.5).

One living message under the girl's card per (manager, contact, performer):
a bold header naming the real counterpart, the round's lines top-to-bottom in
chronological order, and files as WORD-LINKS rather than embedded media.

Owner's shape (ledger 8):
    💬 Айнура (лаборатория)
    — Ты: вот два её старых бланка, глянь 📎 фото 1  📎 фото 2
    — Айнура: приняла, посмотрю
    — Айнура: посмотрела, вот заключение 📎 документ
    [Ответить] [Прочитано]

Names come from the DB registry and are NEVER invented; the fallbacks are
«Лаборатория» / «Врач». Repeated file kinds are numbered and separated by
SPACES only — no dots (owner: «ненавижу точки»).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from apps.potential.features.potential_pipeline.templates.thread_templates import (
    ThreadTemplates,
)
from apps.potential.services.track_state.conversation_state import (
    ConversationPerformer,
)
from libs.files.link_tokens import LinkTarget
from libs.telegram.markdown_html import md_to_telegram_html
from libs.telegram.speech import compose_thread_header, compose_thread_line
from libs.templates.thread_speech import ThreadSpeech

if TYPE_CHECKING:
    from apps.potential.services.track_state.conversation_state import (
        Conversation,
        ConversationItem,
    )
    from libs.files.link_tokens import LinkTokenService

# Two spaces between word-links — the owner's separator, never a dot.
_LINK_SEP = "  "


class ThreadCb(CallbackData, prefix="thr"):
    """The thread's two buttons. `act`: "r" = reply, "k" = read (закрыть).

    `up_to` — the newest event id the RENDERED message shows; [Прочитано]
    watermarks exactly that, never the live DB max (a stale-screen press must
    not swallow a mid-debounce reply). Packed
    `thr:r:9999999:doctor_2nd:99999999` = 33 bytes; even bigint-sized ids stay
    inside the 64-byte budget (handlers.md §15). The str fields are closed
    sets — a garbage value fails the unpack and the press stays inert instead
    of reaching a handler (post-work type review).
    """

    act: Literal["r", "k"]
    cid: int
    perf: Literal["lab", "doctor_1st", "doctor_2nd"]
    up_to: int


@dataclass(frozen=True, slots=True)
class ThreadView:
    """A rendered thread message, ready to send."""

    text: str
    keyboard: InlineKeyboardMarkup


def _file_word(kind: str) -> str:
    if kind == "photo":
        return ThreadSpeech.file_photo()
    if kind == "video":
        return ThreadSpeech.file_video()
    return ThreadSpeech.file_document()


def role_label_for(performer: ConversationPerformer) -> str:
    """The bracketed role in the header — «(лаборатория)» / «(врач)»."""
    if performer is ConversationPerformer.LAB:
        return ThreadSpeech.role_lab()
    return ThreadSpeech.role_doctor()


def fallback_name_for(performer: ConversationPerformer) -> str:
    """The header name when the DB registry has none — never an invention."""
    if performer is ConversationPerformer.LAB:
        return ThreadSpeech.fallback_lab_name()
    return ThreadSpeech.fallback_doctor_name()


def build_thread_keyboard(
    *, contact_id: int, performer: ConversationPerformer, up_to: int
) -> InlineKeyboardMarkup:
    """[Ответить] [Прочитано] — the thread's only two buttons.

    `up_to` = the newest event id THIS render shows. [Прочитано] closes only
    what the manager actually saw: a press on a stale screen while a fresh
    reply is mid-debounce must not swallow the unseen message (post-work
    reviewer finding, reproduction-proven)."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=ThreadTemplates.reply_label(),
                    callback_data=ThreadCb(
                        act="r", cid=contact_id, perf=performer.value, up_to=up_to
                    ).pack(),
                ),
                InlineKeyboardButton(
                    text=ThreadTemplates.read_label(),
                    callback_data=ThreadCb(
                        act="k", cid=contact_id, perf=performer.value, up_to=up_to
                    ).pack(),
                ),
            ]
        ]
    )


async def _file_links(
    item: ConversationItem,
    *,
    links: LinkTokenService,
    conversation_key: str,
    domain: str,
    counts: dict[str, int],
) -> str:
    """This item's files as numbered word-links, joined by SPACES."""
    parts: list[str] = []
    for file_id, kind in zip(item.file_ids, item.file_kinds, strict=True):
        token = await links.create(
            LinkTarget(file_id=file_id, kind=kind),
            conversation_key=conversation_key,
        )
        counts[kind] = counts.get(kind, 0) + 1
        word = _file_word(kind)
        # Numbering starts only once a kind REPEATS in this thread — a lone
        # photo is «📎 фото», never «📎 фото 1» (owner's own example).
        label = word if counts[kind] == 1 else f"{word} {counts[kind]}"
        parts.append(f'<a href="https://{domain}/files/{token}">{label}</a>')
    return _LINK_SEP.join(parts)


async def build_thread_view(
    conversation: Conversation,
    *,
    performer: ConversationPerformer,
    header_name: str,
    role_label: str,
    links: LinkTokenService,
    conversation_key: str,
    contact_id: int,
    domain: str,
) -> ThreadView:
    """Render one performer's current round into a sendable message.

    Every render MINTS fresh link tokens; [Прочитано] kills the whole set, so a
    repost simply mints again. The body arrives brain-composed, so it crosses
    the display boundary here exactly once (the T8 law).
    """
    lines = [compose_thread_header(header_name, role_label)]
    counts: dict[str, int] = {}
    for item in conversation.items:
        body = md_to_telegram_html(item.text, quote=False)
        if item.file_ids:
            file_row = await _file_links(
                item,
                links=links,
                conversation_key=conversation_key,
                domain=domain,
                counts=counts,
            )
            body = f"{body} {file_row}".strip()
        author = None if not item.incoming else (item.author_name or header_name)
        lines.append(compose_thread_line(author, body))
    return ThreadView(
        text="\n".join(lines),
        keyboard=build_thread_keyboard(
            contact_id=contact_id,
            performer=performer,
            up_to=max((i.event_id for i in conversation.items), default=0),
        ),
    )
