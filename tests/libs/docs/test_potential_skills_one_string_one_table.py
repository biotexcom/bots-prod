"""Drift-locks for the manager-skill structure rules (CLAUDE.md § ENGLISH SKILLS).

Two locks, both over `docs/potential/*.md` (non-recursive — `system/` excluded):

1. STRICT-RULE banner — every flat manager skill carries the banner block right
   after its H1. The banner is mandated by CLAUDE.md § SPEC SYNC; 8 of 14 files
   had silently lost it before 2026-06-10, which no test caught.

2. ONE STRING = ONE TABLE — a Cyrillic string that appears in a BODY table
   (before the `## Все строки (RU / UZ)` heading) must NOT also appear inside
   the «Все строки» section of the same file. Body tables are allowed only as
   the SOLE source of a string (per-state `| State | RU | UZ |` format tables);
   condition/logic tables must reference strings by emoji + English meaning.
   Duplicated copies are the prime spec↔code drift source: all 8 real drifts
   found on 2026-06-10 sat in duplicates while the canonical tables were
   correct.

Coverage matches `test_potential_skills_english_only.py` — extend both globs to
`docs/call/` when the call specs migrate to this style.
"""

from __future__ import annotations

import re
from pathlib import Path

_CYRILLIC = re.compile(r"[Ѐ-ӿ]")
_BACKTICKED = re.compile(r"`([^`]+)`")
_SKILLS_DIR = Path(__file__).resolve().parents[3] / "docs" / "potential"
_BANNER_MARK = "!! STRICT RULE !!"
_STRINGS_HEADING = "Все строки"


def _skills() -> list[Path]:
    skills = sorted(_SKILLS_DIR.glob("*.md"))
    assert skills, f"no skill files found in {_SKILLS_DIR}"
    return skills


def test_every_potential_skill_has_strict_rule_banner() -> None:
    missing = [md.name for md in _skills() if _BANNER_MARK not in md.read_text()]
    assert not missing, (
        "manager skills missing the STRICT-RULE banner (mandated by CLAUDE.md "
        f"§ SPEC SYNC): {missing}"
    )


def _strings_section_start(lines: list[str]) -> int:
    for i, line in enumerate(lines):
        if line.startswith("##") and _STRINGS_HEADING in line:
            return i
    return len(lines)


def test_no_body_table_string_duplicated_in_strings_section() -> None:
    offenders: list[str] = []
    for md in _skills():
        lines = md.read_text(encoding="utf-8").splitlines()
        split = _strings_section_start(lines)
        body, strings_section = lines[:split], lines[split:]
        strings_text = "\n".join(strings_section)
        for lineno, line in enumerate(body, 1):
            if "|" not in line:
                continue  # only table rows — prose Cyrillic is locked elsewhere
            for token in _BACKTICKED.findall(line):
                if not _CYRILLIC.search(token):
                    continue
                if f"`{token}`" in strings_text:
                    offenders.append(f"{md.name}:{lineno}: `{token}`")
    assert not offenders, (
        "ONE STRING = ONE TABLE violated — these body-table strings are "
        "duplicated inside «Все строки» of the same skill; keep the canonical "
        "copy in «Все строки» and reference it from the condition table by "
        "emoji + English meaning (CLAUDE.md § ENGLISH SKILLS):\n" + "\n".join(offenders)
    )
