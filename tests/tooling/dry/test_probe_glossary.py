"""Glossary parser + expansion + the real-SKILL.md drift-lock (dry-3 row 4)."""

from pathlib import Path

from tooling.dry.probe.glossary import expand, parse_glossary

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
