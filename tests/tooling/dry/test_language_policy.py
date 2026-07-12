"""LANGUAGE POLICY gate: the dry mechanism is English-only (№19; policy stated
in tooling/dry/README.md — sole legal Cyrillic is the dry skill's glossary
RU-alias table column)."""

import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]
_CYRILLIC = re.compile(r"[а-яА-ЯёЁ]")
_SUFFIXES = {".py", ".yml", ".sh", ".md", ".json"}
# Future LEGAL Cyrillic sites go here — additions are diff-visible (grill §5.5).
_ALLOWED: frozenset[str] = frozenset()


def test_no_cyrillic_inside_the_dry_mechanism() -> None:
    offenders: list[str] = []
    for path in sorted((_ROOT / "tooling/dry").rglob("*")):
        if path.suffix not in _SUFFIXES or "__pycache__" in path.parts:
            continue
        rel = path.relative_to(_ROOT).as_posix()
        if rel in _ALLOWED:
            continue
        if _CYRILLIC.search(path.read_text(encoding="utf-8")):
            offenders.append(rel)
    assert not offenders, f"Cyrillic inside the mechanism: {offenders}"


def test_no_cyrillic_in_dry_skill_outside_glossary_tables() -> None:
    # The README policy names the dry skill in-scope: the SOLE legal Cyrillic
    # is the glossary's RU query-alias data, which lives in `|`-delimited
    # table rows — any Cyrillic on a non-table line is an offender.
    offenders: list[str] = []
    skill_dir = _ROOT / ".claude/skills/dry"
    for path in sorted(skill_dir.glob("*.md")):
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if line.lstrip().startswith("|"):
                continue
            if _CYRILLIC.search(line):
                offenders.append(f"{path.relative_to(_ROOT).as_posix()}:{n}")
    assert not offenders, f"Cyrillic outside glossary tables: {offenders}"
