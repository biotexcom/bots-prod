"""Drift-lock: repo skill/command sizes + part hygiene (harden-skill §6 house caps).

The ceiling for SKILL.md is the official "under 500 lines" (verified against live docs at
adoption); the SAME cap applied to reference parts is a HOUSE convention (a loaded part costs
context exactly like a SKILL.md). Both are enforced here so the promise in harden-skill §6 is
a guard, not documentation. Plugin/global skills are NOT covered — they live outside the repo
and we do not own them.

Enumeration comes from disk via iter_repo_files — no hand-maintained skill list to rot.
"""

from __future__ import annotations

from tests.boundary_helpers import iter_repo_files

_HOUSE_CAP_LINES = 500
_RULE_CAP_LINES = 100  # owner spec: over the cap -> split by domain, children inherit the parent prefix (handlers-* precedent)


def test_skill_and_command_files_within_house_cap() -> None:
    offenders = [
        f"{p}: {n} lines"
        for under in (".claude/skills", ".claude/commands")
        for p in iter_repo_files(suffix=".md", under=under)
        if (n := len(p.read_text(encoding="utf-8").splitlines())) > _HOUSE_CAP_LINES
    ]
    assert offenders == [], (
        "skill/command file over the 500-line cap — shorten prose or split DATA into "
        "one-level parts (harden-skill §6):\n" + "\n".join(offenders)
    )


def test_rule_files_within_owner_cap() -> None:
    offenders = [
        f"{p}: {n} lines"
        for p in iter_repo_files(suffix=".md", under=".claude/rules")
        if (n := len(p.read_text(encoding="utf-8").splitlines())) > _RULE_CAP_LINES
    ]
    assert offenders == [], (
        "rule file over the 100-line owner cap — split by DOMAIN with the parent-prefix "
        "naming (harden-skill rules.md §House cap):\n" + "\n".join(offenders)
    )


def test_no_model_invocation_flags() -> None:
    """Owner policy: Claude invokes every skill/command itself — a
    `disable-model-invocation: true` flag silently makes an artifact human-only and it stops
    running forever. Empty allowlist; a deliberate user-only skill gets an entry here WITH an
    owner note."""
    allowlist: frozenset[str] = frozenset()
    offenders = [
        str(p)
        for under in (".claude/skills", ".claude/commands")
        for p in iter_repo_files(suffix=".md", under=under)
        if str(p) not in allowlist
        and "disable-model-invocation: true" in p.read_text(encoding="utf-8")
    ]
    assert offenders == [], (
        "disable-model-invocation flag found — Claude must be able to invoke everything "
        "(owner policy):\n" + "\n".join(offenders)
    )


def test_skill_parts_carry_no_frontmatter() -> None:
    """One skill = one frontmatter, in SKILL.md; a part with frontmatter starts posing as a
    standalone skill (harden-skill §6)."""
    offenders = [
        str(p)
        for p in iter_repo_files(suffix=".md", under=".claude/skills")
        if p.name != "SKILL.md" and p.read_text(encoding="utf-8").startswith("---\n")
    ]
    assert offenders == [], (
        "reference part carries frontmatter — parts are plain markdown, only SKILL.md "
        "has the header:\n" + "\n".join(offenders)
    )
