"""Drift-lock: manager skills are English-only outside RU/UZ tables.

The manager skills in `ai/surfaces/qa-assistant/<project>/skills/*/SKILL.md` for
every SKILL_PROJECTS project (potential, call, qa, webapp, ad_telegram) are
written ENTIRELY in English — prose AND screen mock-ups — and every Russian/Uzbek
on-screen string lives ONLY in a per-skill `## All strings (RU / UZ)` table
(+ `| State | RU | UZ |` format tables). The in-bot assistant reads the skill
and answers in the manager's language by pulling the RU **or** UZ form from
those tables, so an all-English skeleton guarantees Russian can never leak
into an Uzbek answer.

This test FAILS if any Cyrillic appears OUTSIDE an allowed zone, so the rule
(harden-skill `user-template.md`) cannot silently regress.

Allowed Cyrillic zones:
- markdown table rows (a line containing `|`) — the RU/UZ reference tables
  (incl. the mid-file `| State | RU | UZ |` format tables);
- inline RU/UZ pair lines (a line with ` / ` or ` → ` or `RU:` / `UZ:`) — but
  ONLY inside the `## All strings (RU / UZ)` section (reference notes such as
  month listings and relative-date building blocks);
- the code-literal label `ИМТ` (identical in both languages).
Everywhere else — prose and mock-up fences — Cyrillic is forbidden.

The technical twins under `docs/system/apps/<project>/**` are NOT covered (they
are English by a separate rule and are never shipped as skills).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

_CYRILLIC = re.compile(r"[Ѐ-ӿ]")
_QA = Path(__file__).resolve().parents[3] / "ai" / "surfaces" / "qa-assistant"
# Every project whose flat manager specs ship as assistant skills.
SKILL_PROJECTS = ("potential", "call", "qa", "webapp", "ad_telegram", "lab")
# Code-literal labels that are byte-identical in RU and UZ (so they appear in
# English mock-ups verbatim). Keep this list TINY and justified.
_ALLOWED_LITERALS = ("ИМТ",)


def _strip_allowed_literals(line: str) -> str:
    for lit in _ALLOWED_LITERALS:
        line = line.replace(lit, "")
    return line


def _is_pair_or_table_line(line: str, *, in_strings_section: bool) -> bool:
    """A line where Russian is legitimate reference data, not prose/mock-up.

    Table rows (`|`) are reference anywhere — the per-state format tables sit
    mid-file. Loose pair lines (`/`, `→`, `↔`, `RU:`/`UZ:` tags) are reference
    ONLY inside the "All strings (RU / UZ)" section; in body prose every string
    must live in a table, so a slash-pair there is drift. Mock-up fences are
    checked separately and stay strict — none of these markers excuse Cyrillic
    inside a fence.
    """
    if "|" in line:  # markdown table row (the RU/UZ tables)
        return True
    if not in_strings_section:
        return False
    return (
        "/" in line  # inline `RU`/`UZ` pair (month listings etc.)
        or "→" in line  # `янв.`→`yan.` month pairs
        or "↔" in line  # `… (RU)` ↔ `… (UZ)` lists
        or "RU:" in line
        or "UZ:" in line
        or "(RU)" in line
        or "(UZ)" in line
    )


@pytest.mark.parametrize("project", SKILL_PROJECTS)
def test_manager_skills_have_no_russian_outside_ru_uz_tables(project: str) -> None:
    skills_dir = _QA / project / "skills"
    skills = sorted(skills_dir.glob("*/SKILL.md"))
    assert skills, f"no skill files found in {skills_dir}"

    offenders: list[str] = []
    for md in skills:
        in_fence = False
        in_strings_section = False
        for lineno, raw in enumerate(md.read_text(encoding="utf-8").splitlines(), 1):
            if raw.lstrip().startswith("```"):
                in_fence = not in_fence
                continue
            if not in_fence and raw.startswith("##") and "All strings" in raw:
                in_strings_section = True
            if not _CYRILLIC.search(raw):
                continue
            checked = _strip_allowed_literals(raw)
            if not _CYRILLIC.search(checked):
                continue  # only the whitelisted literal carried Cyrillic
            if in_fence:
                # Mock-up fences must be fully English (bar the ИМТ literal).
                offenders.append(f"{md.parent.name}:{lineno} (mock-up): {raw.strip()}")
            elif not _is_pair_or_table_line(
                checked, in_strings_section=in_strings_section
            ):
                offenders.append(f"{md.parent.name}:{lineno} (prose): {raw.strip()}")

    assert not offenders, (
        f"Russian found OUTSIDE RU/UZ tables in {project} skills "
        '(skills must be English; on-screen strings belong in the "All strings" '
        "table — see harden-skill `user-template.md`):\n" + "\n".join(offenders)
    )
