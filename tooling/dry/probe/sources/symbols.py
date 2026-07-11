"""Probe source 1: the live symbol walk.

Calls ``engine.collect_symbols()`` LIVE — parsing the generated markdown
shards anywhere in ``probe/`` is a defect (grill #14).
"""

from pathlib import Path

from tooling.dry.probe.sources import Candidate, ProbeSource
from tooling.dry.symbols.engine import collect_symbols


def find(terms: frozenset[str], repo_root: Path) -> list[Candidate]:
    """Symbols whose name/qualname/docstring/module hits any query term."""
    out: list[Candidate] = []
    for symbol in collect_symbols(repo_root):
        searchable = (
            f"{symbol.qualname} {symbol.docstring_first_line or ''} {symbol.module}"
        ).casefold()
        if any(term in searchable for term in terms):
            out.append(
                Candidate(
                    key=symbol.qualname,
                    file=symbol.file,
                    line=symbol.line,
                    context=symbol.docstring_first_line or symbol.signature,
                    source=ProbeSource.SYMBOLS,
                    module=symbol.module,
                )
            )
    return out
