"""Glossary parser + expansion + the real-SKILL.md drift-lock (dry-3 row 4)."""

from pathlib import Path

import pytest

from tooling.dry.probe.glossary import canonical_stems, expand, parse_glossary
from tooling.dry.probe.sources import symbols as symbols_source

_ROOT = Path(__file__).resolve().parents[3]

_MINI = """\
## Naming is the search key

| concept | canonical term | synonyms | RU query aliases |
|---|---|---|---|
| map value→value | `<x>_for_<y>` | mapping, lookup | маппинг, соответствие |
"""


def test_parse_and_expand(tmp_path: Path) -> None:
    md = tmp_path / "SKILL.md"
    md.write_text(_MINI)
    rows = parse_glossary(md)
    assert len(rows) == 1
    expanded = expand(["маппинг"], rows)
    assert "mapping" in expanded and "lookup" in expanded


def test_unknown_terms_pass_through(tmp_path: Path) -> None:
    md = tmp_path / "SKILL.md"
    md.write_text(_MINI)
    assert expand(["zzz-nothing"], parse_glossary(md)) == frozenset({"zzz-nothing"})


def test_real_skill_glossary_parses() -> None:  # drift-lock (grill #4)
    rows = parse_glossary(_ROOT / ".claude/skills/dry/SKILL.md")
    assert len(rows) >= 1, "dry SKILL.md glossary table gone/reshaped — probe blind"


@pytest.mark.parametrize(
    ("canonical", "stems"),
    [
        ("`build_*` / `render_*`", ("build", "render")),
        ("`<x>_for_<y>`", ()),
        ("`*_via_chain` / `walk_*`", ("chain", "walk")),
        ("`ensure_*` / `validate_*`", ("ensure", "validate")),
    ],
)
def test_canonical_stems(canonical: str, stems: tuple[str, ...]) -> None:
    assert canonical_stems(canonical) == stems


def test_expand_emits_stems_not_globs(tmp_path: Path) -> None:
    md = tmp_path / "SKILL.md"
    md.write_text(_MINI, encoding="utf-8")
    expanded = expand(["маппинг"], parse_glossary(md))
    assert "mapping" in expanded and "lookup" in expanded
    assert not any("*" in t or "<" in t for t in expanded)


def test_real_glossary_canonical_column_is_live() -> None:
    # kills the "inert CANONICAL column" class: the STEMS alone (no synonyms)
    # of >=1 real-table row must hit the live symbol walk.
    rows = parse_glossary(_ROOT / ".claude/skills/dry/SKILL.md")
    for row in rows:
        stems = frozenset(canonical_stems(row.canonical))
        if stems and symbols_source.find(stems, _ROOT):
            break
    else:
        raise AssertionError("no glossary row's canonical stems hit any symbol")
