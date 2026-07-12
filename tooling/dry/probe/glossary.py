"""Parser for the dry skill's naming glossary + query-term expansion.

The `dry` SKILL.md «Naming is the search key» section carries a 4-column table
(concept | canonical term | synonyms | RU query aliases). ``expand`` folds a
probe query through it: a term hitting any cell of a row pulls in that row's
canonical tokens + synonyms, so a RU query ("mapping" queried as its Russian
alias) finds EN-named symbols.
A drift-lock test (tests/tooling/dry/test_probe_glossary.py) parses the REAL
SKILL.md — a reshaped table reds the suite, never silently blinds the probe.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

_HEADER = "| concept | canonical term | synonyms | RU query aliases |"
_SECTION_MARKER = "Naming is the search key"
_STOPWORDS = frozenset({"for", "via"})
_MIN_STEM = 3
_STEM_SPLIT_RE = re.compile(r"[*<>_]+")


@dataclass(frozen=True, slots=True)
class GlossaryRow:
    """One glossary concept row."""

    concept: str
    canonical: str
    synonyms: tuple[str, ...]
    ru_aliases: tuple[str, ...]


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def canonical_stems(canonical: str) -> tuple[str, ...]:
    """Meaningful stems of a CANONICAL cell (№12).

    Strips ``/``-splits, backticks and glob/placeholder syntax (``*``,
    ``<...>``, ``_`` separators); drops stems shorter than 3 chars and the
    {for, via} stopwords — raw globs never enter the expansion set.
    """
    stems: dict[str, None] = {}
    for part in canonical.split("/"):
        token = part.strip().strip("`")
        for stem in _STEM_SPLIT_RE.split(token):
            if len(stem) >= _MIN_STEM and stem not in _STOPWORDS:
                stems[stem] = None
    return tuple(stems)


def parse_glossary(skill_md: Path) -> tuple[GlossaryRow, ...]:
    """Rows of the FIRST glossary table under the naming section."""
    rows: list[GlossaryRow] = []
    in_section = False
    in_table = False
    for line in skill_md.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            if in_table:
                break
            in_section = _SECTION_MARKER in line
            continue
        if not in_section:
            continue
        if line.strip() == _HEADER:
            in_table = True
            continue
        if not in_table:
            continue
        if not line.strip().startswith("|"):
            break
        cells = _cells(line)
        if len(cells) != 4 or set(cells[0]) <= {"-"}:  # the |---| separator
            continue
        rows.append(
            GlossaryRow(
                concept=cells[0],
                canonical=cells[1],
                synonyms=tuple(s.strip() for s in cells[2].split(",") if s.strip()),
                ru_aliases=tuple(a.strip() for a in cells[3].split(",") if a.strip()),
            )
        )
    return tuple(rows)


def _row_tokens(row: GlossaryRow) -> tuple[str, ...]:
    return (
        row.concept,
        *canonical_stems(row.canonical),
        *row.synonyms,
        *row.ru_aliases,
    )


def expand(terms: Sequence[str], rows: Sequence[GlossaryRow]) -> frozenset[str]:
    """Casefolded input terms + EN tokens of every glossary row a term hits."""
    expanded = {term.casefold() for term in terms}
    for term in terms:
        term_cf = term.casefold()
        for row in rows:
            hit = any(
                term_cf in token.casefold() or token.casefold() in term_cf
                for token in _row_tokens(row)
            )
            if hit:
                expanded.update(t.casefold() for t in canonical_stems(row.canonical))
                expanded.update(s.casefold() for s in row.synonyms)
    return frozenset(expanded)
