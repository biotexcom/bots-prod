"""Drift-lock: the harden-skill file inventory stays the D8 canonical set.

The ф2 reform's shape is load-bearing (SKILL.md routes to these exact parts;
the selfheal machine's recipes live here). A vanished/renamed part breaks the
routing silently — this pins the set. Additions are fine; the canon must exist.
"""

from __future__ import annotations

from tests.boundary_helpers import _REPO_ROOT

_CANON = frozenset(
    {
        "SKILL.md",
        "skills.md",
        "rules.md",
        "brains.md",
        "commands.md",
        "hooks.md",
        "gates.md",
        "claude-md.md",
        "spec-template.md",
        "user-template.md",
        "brain-template.md",
        "self-check.md",
    }
)
_DEAD = frozenset({"skills-global.md"})


def test_harden_inventory_matches_canon() -> None:
    home = _REPO_ROOT / ".claude/skills/harden-skill"
    present = {p.name for p in home.glob("*.md")}
    missing = sorted(_CANON - present)
    resurrected = sorted(_DEAD & present)
    assert missing == [] and resurrected == [], (
        f"harden inventory drifted from the D8 canon — missing: {missing}, "
        f"resurrected dead files: {resurrected}"
    )
