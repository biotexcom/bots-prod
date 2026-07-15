"""Shared candidate model for the reuse probe's sources.

Each ``sources/<name>.py`` exposes ``find(terms, repo_root) -> list[Candidate]``
and ``health(repo_root) -> SourceStatus`` — a 5th source (semantic search,
dry-4) pours into the same shape. Match rule: a candidate matches when ANY
expanded query term is a casefold substring of its searchable text.
"""

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Protocol

from tooling.dry.symbols.engine import has_scan_roots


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
    """One source's degradation verdict for the probe's SOURCES line (№5).

    ``note`` carries the degradation reason and is None when ``ok`` — the
    SOURCES renderer prints its own ``ok`` literal and never reads it then.
    """

    source: ProbeSource
    ok: bool
    note: str | None = None


def scan_root_health(source: ProbeSource, repo_root: Path) -> SourceStatus:
    """Shared health verdict for the sources that walk the apps/libs scan roots."""
    if has_scan_roots(repo_root):
        return SourceStatus(source=source, ok=True)
    return SourceStatus(
        source=source,
        ok=False,
        note=f"no symbol scan root (apps/libs) under {repo_root}",
    )


class SourceModule(Protocol):
    """The contract every ``sources/<name>.py`` module implements.

    METHOD members, not callable attributes: mypy's module-as-protocol
    support drops ``self`` when a module is assigned, while attribute
    members are invariant and reject named-param module functions
    (proven live 2026-07-12, commit 6fa7185f).
    """

    def find(self, terms: frozenset[str], repo_root: Path) -> list[Candidate]: ...

    def health(self, repo_root: Path) -> SourceStatus: ...
