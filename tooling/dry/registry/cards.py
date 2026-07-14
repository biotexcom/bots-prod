"""Parser for the `dry` skill's component cards.

A card is a ``### <dotted.module.path>`` heading followed by a backtick-quoted
repo-relative path line, optionally followed (directly) by a
``**Card scope:** paths `a.py`, `b.py` · verified `<short-sha>``` line — the
freshness back wall (``tooling/dry/cards_freshness.py`` consumes it). Cards
live in ``.claude/skills/dry/SKILL.md``
and any ``cards-*.md`` beside it. The registry generator unions card keys into
its row set; drift-lock 1 asserts every card cites a real, matching module.
"""

import re
from dataclasses import dataclass, replace
from pathlib import Path

_HEADING_RE = re.compile(r"^### (?P<key>[a-z_][a-z0-9_.]+)\s*(?:<!--.*-->)?\s*$")
_PATH_RE = re.compile(r"^`(?P<path>[^`]+)`")
_SCOPE_RE = re.compile(
    r"^\*\*Card scope:\*\* paths (?P<paths>.+?) · verified `(?P<sha>[^`]+)`\s*$"
)
_BACKTICKED_RE = re.compile(r"`([^`]+)`")


@dataclass(frozen=True, slots=True)
class CardScope:
    """The freshness back-wall stamp: scope paths + the sha they were verified at.

    In-memory only — the on-disk Card-scope line format is untouched (№14);
    paths-without-sha AND empty paths are unrepresentable by construction —
    ``git log <sha>..HEAD --`` with ZERO pathspecs is UNRESTRICTED log, so an
    empty-paths scope would silently widen freshness to the whole repo.
    """

    paths: tuple[str, ...]
    sha: str

    def __post_init__(self) -> None:
        if not self.paths:
            raise ValueError(f"CardScope with empty paths (sha {self.sha})")


@dataclass(frozen=True, slots=True)
class Card:
    """One catalog card: dotted component key + its repo-relative path.

    ``scope`` comes from the optional Card-scope line; ``None`` keeps every
    pre-dry-3 caller and card ("unstamped") green. ``file`` is the shard
    filename the card was parsed from — the probe's pointer target.
    """

    key: str
    path: str
    scope: CardScope | None = None
    file: str = ""


def _parse_file(text: str) -> list[Card]:
    cards: list[Card] = []
    pending_key: str | None = None
    scope_target: int | None = None  # index of the card a scope line may stamp
    for line in text.splitlines():
        heading = _HEADING_RE.match(line)
        if heading is not None:
            pending_key = heading.group("key")
            scope_target = None
            continue
        stripped = line.strip()
        if scope_target is not None:  # the line directly after a path line
            scope = _SCOPE_RE.match(stripped)
            paths = (
                tuple(_BACKTICKED_RE.findall(scope.group("paths")))
                if scope is not None
                else ()
            )
            # A scope line with zero backticked paths is NOT a valid stamp —
            # the card stays unstamped (visible in the freshness report)
            # instead of silently widening the git check to the whole repo.
            if scope is not None and paths:
                cards[scope_target] = replace(
                    cards[scope_target],
                    scope=CardScope(paths=paths, sha=scope.group("sha")),
                )
            scope_target = None
            continue
        if pending_key is None or not stripped:
            continue
        path_match = _PATH_RE.match(stripped)
        if path_match is not None:
            cards.append(Card(key=pending_key, path=path_match.group("path")))
            scope_target = len(cards) - 1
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
            cards.extend(
                replace(card, file=file.name)
                for card in _parse_file(file.read_text(encoding="utf-8"))
            )
    return tuple(cards)
