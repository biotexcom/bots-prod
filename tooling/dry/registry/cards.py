"""Parser for the `dry` skill's component cards.

A card is a ``### <dotted.module.path>`` heading followed by a backtick-quoted
repo-relative path line. Cards live in ``.claude/skills/dry/SKILL.md`` and any
``cards-*.md`` beside it. The registry generator unions card keys into its row
set; drift-lock 1 asserts every card cites a real, matching module.
"""

import re
from dataclasses import dataclass
from pathlib import Path

_HEADING_RE = re.compile(r"^### (?P<key>[a-z_][a-z0-9_.]+)\s*(?:<!--.*-->)?\s*$")
_PATH_RE = re.compile(r"^`(?P<path>[^`]+)`")


@dataclass(frozen=True, slots=True)
class Card:
    """One catalog card: dotted component key + its repo-relative path."""

    key: str
    path: str


def _parse_file(text: str) -> list[Card]:
    cards: list[Card] = []
    pending_key: str | None = None
    for line in text.splitlines():
        heading = _HEADING_RE.match(line)
        if heading is not None:
            pending_key = heading.group("key")
            continue
        if pending_key is None or not line.strip():
            continue
        path_match = _PATH_RE.match(line.strip())
        if path_match is not None:
            cards.append(Card(key=pending_key, path=path_match.group("path")))
        pending_key = None
    return cards


def parse_cards(skill_dir: Path) -> tuple[Card, ...]:
    """All cards from SKILL.md + cards-*.md; a missing skill dir yields ()."""
    if not skill_dir.is_dir():
        return ()
    files = [skill_dir / "SKILL.md", *sorted(skill_dir.glob("cards-*.md"))]
    cards: list[Card] = []
    for file in files:
        if file.exists():
            cards.extend(_parse_file(file.read_text()))
    return tuple(cards)
