"""Relayed-speech composer — the ONE format for any human words the bot re-posts
(F2-45): role icon + bold real name + blank line + the words, HTML-escaped here
(templates.md §10). Every send of the composed text MUST pass parse_mode="HTML".
No colon, no role words — the ICON carries the role. Names come from the DB
(managers.pseudonym / doctor full name / nurses / the lab's name)."""

from __future__ import annotations

import html
from collections.abc import Mapping
from types import MappingProxyType

from libs.models.enums import SpeakerRole
from libs.telegram.markdown_html import md_to_telegram_html
from libs.templates.thread_speech import ThreadSpeech

# Pinned forever (owner 2026-07-22, ledger F2-45) — never restyle.
SPEAKER_ICONS: Mapping[SpeakerRole, str] = MappingProxyType(
    {
        SpeakerRole.MANAGER: "👩‍💼",
        SpeakerRole.DOCTOR: "🥼",
        SpeakerRole.CHIEF_DOCTOR: "⚕️",
        SpeakerRole.NURSE: "💉",
        SpeakerRole.LAB_OPERATOR: "🔬",
        SpeakerRole.OWNER: "🎩",
    }
)


def compose_relayed_speech(role: SpeakerRole, name: str, text: str) -> str:
    """HTML body for one relayed human message; caller sends with HTML.

    The NAME is a DB value → plain escape. The WORDS are written by a brain
    (every call site relays a brain-composed payload), so they ride the ONE
    Markdown→HTML converter — fix-2 ledger 10: escaping alone let `**bold**`
    reach the manager as literal asterisks.
    """
    # quote=False on both halves: a text node needs only < > & escaped, and the
    # default would turn every Uzbek apostrophe (ma'lumot, o'sha) into &#x27;
    # noise. The converter keeps the href attribute-escaped regardless.
    return (
        f"{SPEAKER_ICONS[role]} <b>{html.escape(name, quote=False)}</b>"
        f"\n\n{md_to_telegram_html(text, quote=False)}"
    )


def compose_thread_header(display_name: str, role_label: str) -> str:
    """The conversation thread's bold header: «💬 <b>Name</b> (role)».

    fix-2 §4.5. Names come from the DB registry and are never invented — the
    caller passes the fallback («Лаборатория» / «Врач») when the registry has
    none. The role label is already bilingual.
    """
    return f"💬 <b>{html.escape(display_name, quote=False)}</b> ({role_label})"


def compose_thread_line(author: str | None, body_html: str) -> str:
    """One line of the thread: «— Ты: …» for the manager, «— Name: …» else.

    `body_html` arrives ALREADY converted (`md_to_telegram_html(quote=False)`)
    — this composer never double-escapes it (the T6/T8 display law).
    """
    if author is None:
        return f"— {ThreadSpeech.you()}: {body_html}"
    return f"— {html.escape(author, quote=False)}: {body_html}"
