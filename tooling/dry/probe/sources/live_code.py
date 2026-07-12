"""Probe source 3: raw line scan of apps/ + libs/ *.py.

Catches what the symbol walk cannot (private helpers, call sites, comments).
Capped at 50 candidates, deduped by (file, line).
"""

from pathlib import Path

from tooling.dry.common.paths import module_for_path, python_files
from tooling.dry.probe.sources import Candidate, ProbeSource, SourceStatus
from tooling.dry.symbols.engine import has_scan_roots

_MAX_CANDIDATES = 50


def health(repo_root: Path) -> SourceStatus:
    """Degraded when neither scan root exists — the line scan would see nothing."""
    if has_scan_roots(repo_root):
        return SourceStatus(source=ProbeSource.LIVE_CODE, ok=True, note="ok")
    return SourceStatus(
        source=ProbeSource.LIVE_CODE,
        ok=False,
        note=f"no symbol scan root (apps/libs) under {repo_root}",
    )


def find(terms: frozenset[str], repo_root: Path) -> list[Candidate]:
    """Source lines hitting any query term (casefold substring)."""
    out: list[Candidate] = []
    seen: set[tuple[str, int]] = set()
    for path in python_files(repo_root):
        rel = path.relative_to(repo_root).as_posix()
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            lowered = line.casefold()
            if not any(term in lowered for term in terms):
                continue
            if (rel, number) in seen:
                continue
            seen.add((rel, number))
            out.append(
                Candidate(
                    key=f"{rel}:{number}",
                    file=rel,
                    line=number,
                    context=line.strip(),
                    source=ProbeSource.LIVE_CODE,
                    module=module_for_path(rel),
                )
            )
            if len(out) >= _MAX_CANDIDATES:
                return out
    return out
