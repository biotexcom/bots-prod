"""Shared candidate model for the reuse probe's sources.

Each ``sources/<name>.py`` exposes ``find(terms, repo_root) -> list[Candidate]``
and ``health(repo_root) -> SourceStatus`` — a 5th source (semantic search,
dry-4) pours into the same shape. Match rule (C3): a candidate matches when ANY
expanded query term is a casefold substring of its searchable text.
"""

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Protocol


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


@dataclass(frozen=True, slots=True)
class SourceStatus:
    """One source's degradation verdict for the probe's SOURCES line (№5)."""

    source: ProbeSource
    ok: bool
    note: str


class SourceModule(Protocol):
    """The contract every ``sources/<name>.py`` module implements.

    METHOD members, not callable attributes: mypy's module-as-protocol
    support drops ``self`` when a module is assigned, while attribute
    members are invariant and reject named-param module functions
    (plan T9 amendment, proven live 2026-07-12).
    """

    def find(self, terms: frozenset[str], repo_root: Path) -> list[Candidate]: ...

    def health(self, repo_root: Path) -> SourceStatus: ...
