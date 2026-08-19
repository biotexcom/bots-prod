"""Drift-lock: part hygiene f7b's 244 parts depend on (design DoD 1).

Two properties the design promises and nothing enforced: a part over 100
lines carries a Contents list (vendor: partial reads must still see the
full scope), and a part never links to another part (vendor: references
stay one level deep from SKILL.md). Both are naked promises until here.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from tests.boundary_helpers import _REPO_ROOT, iter_repo_files

if TYPE_CHECKING:
    import pathlib

#: A markdown link to a sibling .md — the shape C8 forbids between parts.
_MD_LINK = re.compile(r"\]\(([^)#`\s]+\.md)(?:#[^)`\s]+)?\)")
_CONTENTS = re.compile(
    r"^#+\s+(?:Table of )?Contents\s*$", re.IGNORECASE | re.MULTILINE
)
_TOC_FLOOR_LINES = 100


#: SCOPED to f7b's four groups, not repo-wide. Measured 2026-08-19, BEFORE the
#: move: `harden-skill` and `dry` already carry ~20 part->part links and five
#: parts over 100 lines have no Contents list (`dev-plan/self-verify-items.md`,
#: `harden-skill/{brain-template,rules,self-check,skills}.md`). Those are
#: inherited RED — this phase did not arm them and does not absorb them; they
#: are journalled as a selfheal row in B6. DoD 1 promises these two properties
#: of the NEW groups, and that is exactly what is enforced here.
_GROUPS = (
    "writing-python",
    "building-telegram-bots",
    "building-webapps",
    "running-infra",
)


def _parts(under: str) -> tuple[pathlib.Path, ...]:
    return tuple(
        p for p in iter_repo_files(suffix=".md", under=under) if p.name != "SKILL.md"
    )


def _group_parts() -> tuple[pathlib.Path, ...]:
    return tuple(
        part for group in _GROUPS for part in _parts(f".claude/skills/{group}")
    )


def _missing_contents(parts: tuple[pathlib.Path, ...]) -> list[str]:
    missing = []
    for part in parts:
        text = part.read_text(encoding="utf-8")
        if len(text.splitlines()) > _TOC_FLOOR_LINES and not _CONTENTS.search(text):
            missing.append(str(part))
    return missing


#: A repo-relative part path named inside a command. The lookbehind skips
#: `~/.claude/skills/...` — a HOME path is outside this repo and unresolvable
#: here by construction, which is also why this guard is vacuous until f7b
#: repoints the eight existing pointers.
_PART_REF = re.compile(r"(?<![~\w/])\.claude/skills/[A-Za-z0-9._/-]+\.md")


def _dangling_part_refs(
    root: pathlib.Path, commands: tuple[pathlib.Path, ...]
) -> list[str]:
    """Command→part pointers that no longer resolve.

    The command half of a split tool reads its knowledge half by PATH, in
    prose backticks — not as a markdown link — so the link guard in
    `test_skill_size_drift.py` cannot see it. Renaming a part would leave the
    command reading nothing, silently. f7b creates three such pointers on top
    of the two `test-quality.md` already ships.
    """
    dangling: list[str] = []
    for command in sorted(commands):
        for ref in _PART_REF.findall(command.read_text(encoding="utf-8")):
            if not (root / ref).is_file():
                dangling.append(f"{command.name}: {ref}")
    return dangling


def _cross_links(parts: tuple[pathlib.Path, ...]) -> list[str]:
    offenders = []
    for part in parts:
        for target in _MD_LINK.findall(part.read_text(encoding="utf-8")):
            if target.startswith(("http://", "https://", "/")):
                continue
            if (part.parent / target).name != "SKILL.md":
                offenders.append(f"{part}: {target}")
    return offenders


def test_a_long_part_without_contents_is_caught(tmp_path: pathlib.Path) -> None:
    """RED FIXTURE — the live tree is compliant, so this is the proof."""
    (tmp_path / "long.md").write_text("# T\n" + "x\n" * 120, encoding="utf-8")

    assert _missing_contents((tmp_path / "long.md",)) == [str(tmp_path / "long.md")]


def test_a_short_part_needs_no_contents(tmp_path: pathlib.Path) -> None:
    (tmp_path / "short.md").write_text("# T\n" + "x\n" * 20, encoding="utf-8")

    assert _missing_contents((tmp_path / "short.md",)) == []


def test_a_part_linking_another_part_is_caught(tmp_path: pathlib.Path) -> None:
    """RED FIXTURE — zero part→part links exist today (measured 2026-08-19)."""
    (tmp_path / "a.md").write_text("[x](b.md)\n[up](SKILL.md)\n", encoding="utf-8")

    assert _cross_links((tmp_path / "a.md",)) == [f"{tmp_path / 'a.md'}: b.md"]


def test_a_command_pointing_at_a_missing_part_is_caught(tmp_path: pathlib.Path) -> None:
    """RED FIXTURE — zero REPO-relative command→part pointers exist today
    (measured 2026-08-19: all eight are still `~/`-prefixed home paths, which
    the lookbehind skips by construction)."""
    (tmp_path / "c.md").write_text(
        "read `.claude/skills/writing-python/gone.md` "
        "and `~/.claude/skills/x/SKILL.md`\n",
        encoding="utf-8",
    )

    assert _dangling_part_refs(tmp_path, (tmp_path / "c.md",)) == [
        "c.md: .claude/skills/writing-python/gone.md"
    ]


def test_every_long_group_part_carries_a_contents_list() -> None:
    missing = _missing_contents(_group_parts())

    assert missing == [], (
        "part over 100 lines with no '## Contents' list — a partial read cannot "
        "see its scope (vendor best-practices):\n" + "\n".join(missing)
    )


def test_group_parts_do_not_link_to_other_parts() -> None:
    offenders = _cross_links(_group_parts())

    assert offenders == [], (
        "part links to another part — references stay ONE level deep from "
        "SKILL.md (vendor best-practices; design B2-B5 'flat'):\n"
        + "\n".join(offenders)
    )


def test_every_command_part_pointer_resolves() -> None:
    dangling = _dangling_part_refs(
        _REPO_ROOT, iter_repo_files(suffix=".md", under=".claude/commands")
    )

    assert dangling == [], (
        "command points at a part that is not there — the split tool's two "
        "halves drifted apart (plan N12):\n" + "\n".join(dangling)
    )
