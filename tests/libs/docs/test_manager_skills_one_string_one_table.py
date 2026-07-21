"""Drift-locks for the manager-skill structure rules (harden-skill `user-template.md`).

Two locks, both over `ai/surfaces/qa-assistant/<project>/skills/*/SKILL.md` for
every SKILL_PROJECTS project:

1. STRICT-RULE banner — every manager skill carries the banner block right
   after its H1. The banner is mandated by harden-skill `user-template.md`;
   8 of 14 files had silently lost it before 2026-06-10, which no test caught.

2. ONE STRING = ONE TABLE — a Cyrillic string that appears in a BODY table
   (before the `## All strings (RU / UZ)` heading) must NOT also appear inside
   the "All strings" section of the same file. Body tables are allowed only as
   the SOLE source of a string (per-state `| State | RU | UZ |` format tables);
   condition/logic tables must reference strings by emoji + English meaning.
   Duplicated copies are the prime spec↔code drift source: all 8 real drifts
   found on 2026-06-10 sat in duplicates while the canonical tables were
   correct.

Coverage matches `test_manager_skills_english_only.py` — both parametrize over
SKILL_PROJECTS; add new projects there when their specs migrate to this style.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from tests.libs.docs.test_manager_skills_english_only import SKILL_PROJECTS

_CYRILLIC = re.compile(r"[Ѐ-ӿ]")
_BACKTICKED = re.compile(r"`([^`]+)`")
_QA = Path(__file__).resolve().parents[3] / "ai" / "surfaces" / "qa-assistant"
_BANNER_MARK = "!! STRICT RULE !!"
_STRINGS_HEADING = "All strings"


def _skills(project: str) -> list[Path]:
    skills_dir = _QA / project / "skills"
    skills = sorted(skills_dir.glob("*/SKILL.md"))
    assert skills, f"no skill files found in {skills_dir}"
    return skills


@pytest.mark.parametrize("project", SKILL_PROJECTS)
def test_every_manager_skill_has_strict_rule_banner(project: str) -> None:
    missing = [
        md.parent.name for md in _skills(project) if _BANNER_MARK not in md.read_text()
    ]
    assert not missing, (
        "manager skills missing the STRICT-RULE banner (mandated by "
        f"harden-skill `user-template.md`): {missing}"
    )


def _strings_section_start(lines: list[str]) -> int:
    for i, line in enumerate(lines):
        if line.startswith("##") and _STRINGS_HEADING in line:
            return i
    return len(lines)


@pytest.mark.parametrize("project", SKILL_PROJECTS)
def test_no_body_table_string_duplicated_in_strings_section(project: str) -> None:
    offenders: list[str] = []
    for md in _skills(project):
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
                    offenders.append(f"{md.parent.name}:{lineno}: `{token}`")
    assert not offenders, (
        "ONE STRING = ONE TABLE violated — these body-table strings are "
        'duplicated inside "All strings" of the same skill; keep the canonical '
        'copy in "All strings" and reference it from the condition table by '
        "emoji + English meaning (harden-skill `user-template.md`):\n"
        + "\n".join(offenders)
    )
