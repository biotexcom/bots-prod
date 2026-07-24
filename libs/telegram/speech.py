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
    """HTML body for one relayed human message; caller sends with HTML."""
    # quote=False: a text node needs only < > & escaped — the default would turn
    # every Uzbek apostrophe (ma'lumot, o'sha) into &#x27; noise.
    return (
        f"{SPEAKER_ICONS[role]} <b>{html.escape(name, quote=False)}</b>"
        f"\n\n{html.escape(text, quote=False)}"
    )
