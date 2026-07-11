"""Probe source 3: raw line scan of apps/ + libs/ *.py.

Catches what the symbol walk cannot (private helpers, call sites, comments).
Capped at 50 candidates, deduped by (file, line).
"""

from pathlib import Path

from tooling.dry.probe.sources import Candidate, ProbeSource

_SCAN_ROOTS = ("apps", "libs")
_MAX_CANDIDATES = 50


def _module_of(rel: str) -> str:
    return rel.removesuffix(".py").replace("/", ".")


def find(terms: frozenset[str], repo_root: Path) -> list[Candidate]:
    """Source lines hitting any query term (casefold substring)."""
    out: list[Candidate] = []
    seen: set[tuple[str, int]] = set()
    for top in _SCAN_ROOTS:
        base = repo_root / top
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.py")):
            if "__pycache__" in path.parts:
                continue
            rel = path.relative_to(repo_root).as_posix()
            for number, line in enumerate(path.read_text().splitlines(), 1):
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
                        module=_module_of(rel),
                    )
                )
                if len(out) >= _MAX_CANDIDATES:
                    return out
    return out
