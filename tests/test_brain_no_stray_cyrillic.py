"""Retro 2026-07-18 §9 — the absolute "zero Cyrillic" brain promise gets a
deterministic guard, not prose review.

CLAUDE.md: "STRICT ENGLISH everywhere ... The exceptions are enumerated by
skills/rules: user-facing strings via _t(ru, uz), RU/UZ verbatim tables,
persisted RU enums." For prod BRAIN files (the LLM's own instructions under
`ai/**`) those exceptions surface as markdown table rows (the RU/UZ glossary
columns) and explicitly quoted human-visible strings (« » or backticks) — a
verbatim example the brain must recognise or echo. Anything else is brain
PROSE, which stays English — the owner interrupted twice over Russian
leaking into brain prose before this guard existed.

`ai/surfaces/qa-assistant/**/skills/*/SKILL.md` already carries its own guard
(`tests/libs/docs/test_manager_skills_english_only.py`); this test covers
every OTHER prod brain file, the ones that guard does not reach.

The detector is `libs.core.uzbek_latin.contains_cyrillic`, which spans every
Cyrillic Unicode block — not just U+0400-04FF, the narrow range whose blind
spot let 251 of the 507 Cyrillic codepoints leak past `latinize_uzbek`'s
first test (same retro finding). A new guard must not repeat that mistake.
"""

from __future__ import annotations

import re
from pathlib import Path

from libs.core.uzbek_latin import contains_cyrillic
from tests.boundary_helpers import iter_repo_files

_QUOTED = re.compile(r"«[^»]*»|`[^`]*`")


def _prod_brain_files() -> list[Path]:
    return [
        p
        for p in iter_repo_files(suffix=".md", under="ai")
        if "qa-assistant" not in p.parts
    ]


def test_prod_brain_files_have_no_stray_cyrillic() -> None:
    files = _prod_brain_files()
    assert files, "no prod brain files found under ai/ — helper or tree is broken"
    offenders: list[str] = []
    for path in files:
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if "|" in line:  # markdown table row — the RU/UZ glossary columns
                continue
            if contains_cyrillic(_QUOTED.sub("", line)):
                offenders.append(f"{path}:{lineno}: {line.strip()}")
    assert not offenders, (
        "Cyrillic outside a quoted human-visible string (« » or backticks) or "
        "a RU/UZ table row in a prod brain file — CLAUDE.md 'STRICT ENGLISH "
        "everywhere'; quote the string or move it into a table:\n"
        + "\n".join(offenders)
    )
