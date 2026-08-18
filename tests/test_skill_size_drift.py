"""Drift-lock: repo skill/command sizes + part hygiene (harden-skill §6 house caps).

House hard cap 250 lines per SKILL.md / part / command (owner 2026-07-18 —
tighter than the official ceiling: smaller loads, split earlier; a loaded part
costs context exactly like a SKILL.md). Enforced here so the harden-skill §6
promise is a guard, not documentation. Plugin/global skills are NOT covered —
outside the repo, not ours.

Enumeration comes from disk via iter_repo_files — no hand-maintained skill list to rot.
"""

from __future__ import annotations

import re

from tests.boundary_helpers import _REPO_ROOT, iter_repo_files

# Owner 2026-07-18: hard cap 250 (was 500) — smaller loads, split earlier;
# soft review threshold 200 lives in harden-skill §6 prose.
_HOUSE_CAP_LINES = 250
# Owner spec: over the cap -> split by domain, children inherit the parent
# prefix (the handlers-* precedent).
_RULE_CAP_LINES = 100


def test_skill_and_command_files_within_house_cap() -> None:
    """The cap covers the REPO only, by construction: `iter_repo_files` is
    git's file list, and `~/.claude/skills` is not in this repo (A4.1).

    That is why f7b SPLITS before it moves. 18 of the 27 home heads are over
    this cap today, so a move-then-split order would switch the guard on over
    ~37,000 unchecked lines and land the phase red on arrival.
    """
    offenders = [
        f"{p}: {n} lines"
        for under in (".claude/skills", ".claude/commands")
        for p in iter_repo_files(suffix=".md", under=under)
        if (n := len(p.read_text(encoding="utf-8").splitlines())) > _HOUSE_CAP_LINES
    ]
    assert offenders == [], (
        f"skill/command file over the {_HOUSE_CAP_LINES}-line cap — shorten prose "
        "or split DATA into one-level parts (harden-skill §6):\n"
        + "\n".join(offenders)
    )


def test_rule_files_within_owner_cap() -> None:
    offenders = [
        f"{p}: {n} lines"
        for p in iter_repo_files(suffix=".md", under=".claude/rules")
        if (n := len(p.read_text(encoding="utf-8").splitlines())) > _RULE_CAP_LINES
    ]
    assert offenders == [], (
        "rule file over the 100-line owner cap — split by DOMAIN with the "
        "parent-prefix naming (harden-skill rules.md §House cap):\n"
        + "\n".join(offenders)
    )


def test_no_model_invocation_flags() -> None:
    """Owner policy: Claude invokes every skill/command itself — an invocation
    flag silently makes an artifact human-only and it stops running forever.
    Empty allowlist; a deliberate user-only skill gets an entry WITH an owner
    note."""
    allowlist: frozenset[str] = frozenset()
    flag = re.compile(r"^disable-model-invocation: true", re.MULTILINE)
    offenders = [
        str(p)
        for under in (".claude/skills", ".claude/commands")
        for p in iter_repo_files(suffix=".md", under=under)
        if str(p) not in allowlist and flag.search(p.read_text(encoding="utf-8"))
    ]
    assert offenders == [], (
        "disable-model-invocation flag found — Claude must be able to invoke "
        "everything (owner policy):\n" + "\n".join(offenders)
    )


def test_skill_relative_md_links_resolve() -> None:
    """A dead relative link inside a skill breaks progressive disclosure — the
    reader is told to open a part that is not there. Park-wide guard."""
    md_link = re.compile(r"\]\(([^)#`\s]+\.md)\)")
    broken = [
        f"{p}: {target}"
        for p in iter_repo_files(suffix=".md", under=".claude/skills")
        for target in md_link.findall(p.read_text(encoding="utf-8"))
        if not target.startswith(("http://", "https://", "/"))
        and not (p.parent / target).is_file()
    ]
    assert broken == [], (
        "dead relative .md link inside a skill — repoint or restore the part:\n"
        + "\n".join(broken)
    )


def test_skill_parts_carry_no_frontmatter() -> None:
    """One skill = one frontmatter, in SKILL.md; a part with frontmatter starts
    posing as a standalone skill (harden-skill §6)."""
    offenders = [
        str(p)
        for p in iter_repo_files(suffix=".md", under=".claude/skills")
        if p.name != "SKILL.md" and p.read_text(encoding="utf-8").startswith("---\n")
    ]
    assert offenders == [], (
        "reference part carries frontmatter — parts are plain markdown, only SKILL.md "
        "has the header:\n" + "\n".join(offenders)
    )


def test_the_size_walk_reaches_nested_parts() -> None:
    """Positive control: the cap is repo-wide, PARTS included.

    f7b lands ~37,000 lines of skill content as nested parts; a walk that only
    saw `*/SKILL.md` would go green over every one of them while the tree
    looked perfect. Nothing else asserts the enumeration descends, so a future
    narrowing would pass silently.

    The count is of NON-SKILL.md files on purpose: "the path contains a slash"
    is true of `dry/SKILL.md` too and would pass on a heads-only walk.
    """
    walked = {
        p.relative_to(_REPO_ROOT).as_posix()
        for p in iter_repo_files(suffix=".md", under=".claude/skills")
    }
    parts = {p for p in walked if not p.endswith("/SKILL.md")}

    assert ".claude/skills/dry/cards-libs.md" in parts
    assert ".claude/skills/harden-skill/spec-template.md" in parts
    assert len(parts) >= 27, "the walk stopped seeing parts"
