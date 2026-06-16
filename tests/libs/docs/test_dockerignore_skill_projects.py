"""Drift-lock (§11.6): every SKILL_PROJECTS project (parsed from the setup
script) has a matching `!docs/<proj>` re-include in .dockerignore, AND at least
one flat docs/<proj>/*.md spec exists — so a project can never be silently
dropped from the Docker build context (webapp + ad_telegram were)."""

from __future__ import annotations

import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]


def _skill_projects() -> list[str]:
    text = (_ROOT / "scripts" / "setup_qa_assistant.sh").read_text(encoding="utf-8")
    m = re.search(r"SKILL_PROJECTS=\(([^)]*)\)", text)
    assert m, "SKILL_PROJECTS not found in setup_qa_assistant.sh"
    return m.group(1).split()


def test_every_skill_project_reincluded_and_has_specs() -> None:
    ignore = (_ROOT / ".dockerignore").read_text(encoding="utf-8")
    missing_include, missing_specs = [], []
    for proj in _skill_projects():
        if not re.search(rf"^!docs/{re.escape(proj)}\b", ignore, re.MULTILINE):
            missing_include.append(proj)
        if not list((_ROOT / "docs" / proj).glob("*.md")):
            missing_specs.append(proj)
    assert missing_include == [], (
        f".dockerignore missing !docs/<proj> for: {missing_include}"
    )
    assert missing_specs == [], f"no flat specs for SKILL_PROJECTS: {missing_specs}"
