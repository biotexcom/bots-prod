"""Probe source 2: docs/system/dry-registry.md table rows.

Parses the lock-3-stable ``| `key` | `path` | description | consumers |``
row format (header English after dry-3 Task 5). Also exposes
``consumers_by_module`` — the liveness join for the probe's ranking (C2).
"""

import re
from pathlib import Path

from tooling.dry.probe.sources import Candidate, ProbeSource, SourceStatus

_ROW_RE = re.compile(
    r"^\| `(?P<key>[^`]+)` \| `(?P<path>[^`]+)` \| (?P<desc>.*?)"
    r" \| (?P<consumers>\d+) \| "
)


def _registry_path(repo_root: Path) -> Path:
    return repo_root / "docs/system/dry-registry.md"


def health(repo_root: Path) -> SourceStatus:
    """Degraded when the registry file is missing or parses to zero rows."""
    if not _registry_path(repo_root).exists():
        return SourceStatus(
            source=ProbeSource.REGISTRY,
            ok=False,
            note="MISSING (docs/system/dry-registry.md)",
        )
    if not consumers_by_module(repo_root):
        return SourceStatus(source=ProbeSource.REGISTRY, ok=False, note="0 rows parsed")
    return SourceStatus(source=ProbeSource.REGISTRY, ok=True, note="ok")


def find(terms: frozenset[str], repo_root: Path) -> list[Candidate]:
    """Registry rows whose key or description hits any query term."""
    registry = _registry_path(repo_root)
    if not registry.exists():
        return []
    out: list[Candidate] = []
    for line in registry.read_text(encoding="utf-8").splitlines():
        match = _ROW_RE.match(line)
        if match is None:
            continue
        searchable = f"{match.group('key')} {match.group('desc')}".casefold()
        if any(term in searchable for term in terms):
            out.append(
                Candidate(
                    key=match.group("key"),
                    file=match.group("path"),
                    line=0,
                    context=match.group("desc"),
                    source=ProbeSource.REGISTRY,
                    module=match.group("key"),
                )
            )
    return out


def consumers_by_module(repo_root: Path) -> dict[str, int]:
    """Registry consumer counts keyed by module — the ranking join (C2)."""
    registry = _registry_path(repo_root)
    if not registry.exists():
        return {}
    return {
        match.group("key"): int(match.group("consumers"))
        for line in registry.read_text(encoding="utf-8").splitlines()
        if (match := _ROW_RE.match(line)) is not None
    }
