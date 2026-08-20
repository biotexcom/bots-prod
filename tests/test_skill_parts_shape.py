"""Drift-lock: part hygiene f7b's four part groups depend on (design DoD 1).

Two properties the design promises and nothing enforced: a part over 100
lines carries a Contents list (vendor: partial reads must still see the
full scope), and a part never links to another part (vendor: references
stay one level deep from SKILL.md). Both are naked promises until here.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from tests.boundary_helpers import _REPO_ROOT, iter_repo_files
from tests.test_skill_size_drift import _heading_slugs

if TYPE_CHECKING:
    import pathlib

#: A markdown link to a sibling .md — the shape C8 forbids between parts.
_MD_LINK = re.compile(r"\]\(([^)#`\s]+\.md)(?:#[^)`\s]+)?\)")
_CONTENTS = re.compile(
    r"^#+\s+(?:Table of )?Contents\s*$", re.IGNORECASE | re.MULTILINE
)
_TOC_FLOOR_LINES = 100


#: SCOPED to f7b's four groups, not repo-wide. Measured 2026-08-19, BEFORE the
#: move: `harden-skill` alone already carries ~18 part->part markdown links
#: (`dry`'s sibling references are backtick prose, invisible to `_MD_LINK`)
#: and five parts over 100 lines have no Contents list
#: (`dev-plan/self-verify-items.md`,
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
#: here by construction. The guard was vacuous until f7b's B2/B5
#: (`137759ba5` / `2c9d9e145`) made the command pointers repo-relative.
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


#: A same-file anchor link — `](#section)`. `_MD_LINK` (and the resolver in
#: `test_skill_size_drift.py`) require a `.md` filename before the anchor, so
#: these were checked by NOTHING — and a carved part keeps its source's TOC
#: pointing at sections that left for sibling parts (the exact dead end plan
#: N3.3 forbids; found live by the Post-work test-coverage review).
_SAME_FILE_ANCHOR = re.compile(r"\]\(#([^)`\s]+)\)")

#: An explicit `{#custom-id}` heading override, which `_heading_slugs`'s
#: GitHub-rule slugging does not produce.
_EXPLICIT_ID = re.compile(r"^#+\s.*\{#([^}]+)\}\s*$", re.MULTILINE)


def _dead_anchors(parts: tuple[pathlib.Path, ...]) -> list[str]:
    dead = []
    for part in parts:
        text = part.read_text(encoding="utf-8")
        slugs = _heading_slugs(text) | set(_EXPLICIT_ID.findall(text))
        for anchor in _SAME_FILE_ANCHOR.findall(text):
            if anchor not in slugs:
                dead.append(f"{part}: #{anchor}")
    return dead


#: A bare backticked part filename — `part-name.md` — the prose-reference
#: style plan N3.2 mandates INSTEAD of markdown links. Nothing resolved
#: these: `_MD_LINK` needs `](…)` syntax and `_PART_REF` needs the full
#: `.claude/skills/` prefix, so renaming a part could silently orphan every
#: prose mention of it (Post-work test-coverage review).
_BARE_MD_MENTION = re.compile(r"`([A-Za-z0-9][A-Za-z0-9._-]*\.md)`")


def _unresolvable_mentions(
    parts: tuple[pathlib.Path, ...], known_basenames: frozenset[str]
) -> list[str]:
    """Backticked `.md` mentions naming a file that exists NOWHERE in the repo.

    Deliberately loose in one direction: a mention resolving anywhere in the
    repo passes, because prose legitimately names `CLAUDE.md`, rule files and
    cross-group parts. A RENAMED sibling resolves nowhere and is caught.
    """
    offenders = []
    for part in parts:
        for name in _BARE_MD_MENTION.findall(part.read_text(encoding="utf-8")):
            if name not in known_basenames:
                offenders.append(f"{part}: {name}")
    return offenders


def _unlisted(index_text: str, part_names: tuple[str, ...]) -> list[str]:
    """Parts on disk that their group's SKILL.md never mentions.

    The reverse direction — an index row pointing at a missing file — is
    caught by the markdown-link resolver in `test_skill_size_drift.py`; a
    part ADDED to disk but left out of the index was proven only by the
    carve-time scratch script (`others/f7b/verify.py`, gitignored and gone),
    so this is its durable replacement (Post-work test-coverage review).
    """
    return [name for name in part_names if name not in index_text]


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
    """RED FIXTURE — proves the guard can fail. Before f7b's B2/B5
    (`137759ba5` / `2c9d9e145`) repointed them, every live command pointer
    was a `~/`-prefixed home path, which the lookbehind skips by
    construction."""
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


def test_a_dead_same_file_anchor_is_caught(tmp_path: pathlib.Path) -> None:
    """RED FIXTURE — a live heading, a `{#custom-id}` override and one dead
    anchor: only the dead one is reported."""
    part = tmp_path / "p.md"
    part.write_text(
        "# T\n\n- [ok](#live-section)\n- [ok](#custom-id)\n- [dead](#gone)\n\n"
        "## Live Section\n\n## Styled {#custom-id}\n",
        encoding="utf-8",
    )

    assert _dead_anchors((part,)) == [f"{part}: #gone"]


def test_group_part_anchors_resolve_to_a_real_heading() -> None:
    dead = _dead_anchors(_group_parts())

    assert dead == [], (
        "same-file anchor points at a heading that is not there — a carved "
        "part kept its source's Contents rows for sections that moved to "
        "sibling parts (plan N3.3):\n" + "\n".join(dead)
    )


def test_a_mention_of_a_vanished_part_is_caught(tmp_path: pathlib.Path) -> None:
    """RED FIXTURE — `known` holds one name; mentioning the other flags."""
    part = tmp_path / "p.md"
    part.write_text("read `alive.md`, never `vanished.md`\n", encoding="utf-8")

    offenders = _unresolvable_mentions((part,), frozenset({"alive.md"}))

    assert offenders == [f"{part}: vanished.md"]


def test_every_bare_part_mention_resolves_somewhere() -> None:
    known = frozenset(p.name for p in iter_repo_files(suffix=".md"))
    offenders = _unresolvable_mentions(_group_parts(), known)

    assert offenders == [], (
        "prose mentions a .md file that exists nowhere in the repo — a "
        "renamed part orphaned its backtick references (plan N3.2 chose "
        "prose over links; this is the resolver those references never "
        "had):\n" + "\n".join(offenders)
    )


def test_an_unlisted_part_is_caught() -> None:
    """RED FIXTURE — pure-text check, no filesystem needed."""
    assert _unlisted("[a](a.md) and b.md", ("a.md", "b.md", "c.md")) == ["c.md"]


def test_every_group_part_is_listed_in_its_index() -> None:
    offenders = []
    for group in _GROUPS:
        index = (_REPO_ROOT / f".claude/skills/{group}/SKILL.md").read_text(
            encoding="utf-8"
        )
        names = tuple(p.name for p in _parts(f".claude/skills/{group}"))
        offenders += [f"{group}: {name}" for name in _unlisted(index, names)]

    assert offenders == [], (
        "part exists on disk but its group's SKILL.md never mentions it — "
        "the router cannot send a reader there:\n" + "\n".join(offenders)
    )
