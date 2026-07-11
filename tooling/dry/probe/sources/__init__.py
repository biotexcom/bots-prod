"""Shared candidate model for the reuse probe's sources.

Each ``sources/<name>.py`` exposes ``find(terms, repo_root) -> list[Candidate]``
— a 5th source (semantic search, dry-4) pours into the same shape. Match rule
(C3): a candidate matches when ANY expanded query term is a casefold substring
of its searchable text.
"""

from dataclasses import dataclass
from enum import StrEnum


class ProbeSource(StrEnum):
    """Which of the probe's sources produced a candidate."""

    SYMBOLS = "symbols"
    REGISTRY = "registry"
    LIVE_CODE = "live_code"
    FEATURES = "features"


@dataclass(frozen=True, slots=True)
class Candidate:
    """One probe hit: a symbol, registry row, code line, or feature spec."""

    key: str
    file: str
    line: int
    context: str
    source: ProbeSource
    module: str | None
