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
