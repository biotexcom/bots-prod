"""LANGUAGE POLICY gate: tooling/dry is English-only (№19, design §4.19)."""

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
