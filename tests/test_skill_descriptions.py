"""Drift-lock: a retired skill must stay REACHABLE through some description.

A4.3. When f7b merges a skill into a group, the skill's directory stops
existing and its `description` — the only thing the harness matches a user's
question against — goes with it. Nothing else on this estate detects that:
the tree is clean, every link resolves, every file is under the cap, and the
knowledge is simply never opened again. Silent trigger loss is the failure
mode this guard exists for.

Lives in its own file rather than in `test_skill_size_drift.py`: that file was
201 lines after T15, and this guard plus T17's docstring would have pushed it
over its OWN 250-line house cap (the plan's stated contingency).
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from pathlib import Path

import yaml

from tests.boundary_helpers import _REPO_ROOT, iter_repo_files

#: The ONE source of retired names (grill finding 7). A guard that hardcodes
#: them goes stale-green the first time a name changes and nobody updates the
#: copy — so both this guard and the trigger runner read this file.
_RETIRED = _REPO_ROOT / "tooling/skills/trigger_bank/retired.json"

_DESCRIPTION = re.compile(r"^description:\s*(.+)$", re.MULTILINE)


#: The vendor's description cap the plan pinned as C5.
_DESCRIPTION_CAP = 1024


def _frontmatter_offenders(skills: Sequence[Path]) -> list[str]:
    """SKILL.md files whose frontmatter is broken as DATA.

    Parses (never regex-reads) each frontmatter and checks the description is
    a real one-line string under the vendor cap — the properties every
    consumer of the value assumes and, before the Post-work review, nothing
    re-verified after authoring time (plan C5/C9 were run-once checklist
    items).
    """
    offenders: list[str] = []
    for skill in skills:
        text = skill.read_text(encoding="utf-8")
        if not text.startswith("---\n"):
            offenders.append(f"{skill}: no frontmatter block")
            continue
        try:
            parsed = yaml.safe_load(text.split("---\n", 2)[1])
        except yaml.YAMLError as exc:
            offenders.append(f"{skill}: {str(exc).splitlines()[0]}")
            continue
        if not isinstance(parsed, dict) or "description" not in parsed:
            offenders.append(f"{skill}: frontmatter has no `description` key")
            continue
        description = parsed["description"]
        if not isinstance(description, str):
            offenders.append(
                f"{skill}: `description` is {type(description).__name__}, not a string"
            )
            continue
        if "\n" in description:
            offenders.append(f"{skill}: `description` spans multiple lines")
        if len(description) > _DESCRIPTION_CAP:
            offenders.append(
                f"{skill}: `description` is {len(description)} chars — the "
                f"vendor cap is {_DESCRIPTION_CAP} (C5)"
            )
    return offenders


def test_every_skill_frontmatter_is_valid_yaml() -> None:
    """A description is DATA, and unquoted YAML data breaks on a colon.

    f7b's group descriptions read "…reviewing Python: asyncio TaskGroup…".
    Unquoted, YAML reads that inner `: ` as a nested mapping and the whole
    frontmatter fails to parse — the editor showed "Nested mappings are not
    allowed in compact mappings" while Claude Code's own lenient reader still
    listed the skill, so the breakage was INVISIBLE from inside the harness.
    Nothing checked that frontmatter parses at all; every other guard here
    reads the description with a regex, which is exactly as lenient.

    Caught by the owner reading the file in his editor (2026-08-19), which is
    the one reader this estate had no test for.
    """
    offenders = _frontmatter_offenders(
        sorted(iter_repo_files(suffix="SKILL.md", under=".claude/skills"))
    )

    assert offenders == [], (
        "SKILL.md frontmatter does not parse as YAML — quote the value if it "
        "contains a colon:\n" + "\n".join(offenders)
    )


def test_a_broken_frontmatter_is_caught(tmp_path: Path) -> None:
    """RED FIXTURE — one file per failure class the offender walk knows."""
    cases = {
        "unquoted-colon": "---\nname: x\ndescription: bad: colon\n---\n",
        "not-a-string": "---\nname: x\ndescription: {a: b}\n---\n",
        "multiline": "---\nname: x\ndescription: |\n  two\n  lines\n---\n",
        "over-cap": f'---\nname: x\ndescription: "{"y" * 1025}"\n---\n',
        "clean": '---\nname: x\ndescription: "fine"\n---\n',
    }
    files = {}
    for stem, body in cases.items():
        files[stem] = tmp_path / stem / "SKILL.md"
        files[stem].parent.mkdir()
        files[stem].write_text(body, encoding="utf-8")

    offenders = "\n".join(_frontmatter_offenders(sorted(files.values())))

    assert str(files["clean"]) not in offenders
    for stem in ("unquoted-colon", "not-a-string", "multiline", "over-cap"):
        assert str(files[stem]) in offenders, f"{stem} not caught"


def _group_description(group_dir: Path) -> str:
    """The `description` line of a group's SKILL.md frontmatter, lowercased."""
    skill_md = group_dir / "SKILL.md"
    if not skill_md.is_file():
        return ""
    found = _DESCRIPTION.search(skill_md.read_text(encoding="utf-8"))
    return found.group(1).lower() if found else ""


def _missing_triggers(
    retired: Sequence[Mapping[str, object]], skills: Path
) -> list[str]:
    """Retired names/phrases that no group description carries any more.

    Matching is a case-insensitive substring test: the description is prose,
    and a phrase like `asyncpg` has to appear somewhere in it for a question
    mentioning asyncpg to route to the group that absorbed it.
    """
    missing: list[str] = []
    for row in retired:
        group = str(row["group"])
        name = str(row["name"])
        description = _group_description(skills / group)
        triggers = row["triggers"]
        assert isinstance(triggers, list), (
            f"retired.json row {name!r}: `triggers` must be a list, got "
            f"{type(triggers).__name__} — a bare string would silently narrow "
            "this guard to the name alone"
        )
        phrases = [name, *(str(trigger) for trigger in triggers)]
        absent = [phrase for phrase in phrases if phrase.lower() not in description]
        if absent:
            missing.append(
                f"{group}: {name} — missing "
                + ", ".join(f"'{phrase}'" for phrase in absent)
            )
    return missing


def test_a_retired_skill_whose_phrases_vanished_is_caught(tmp_path: Path) -> None:
    """RED FIXTURE (C11) — `retired` was empty until f7b's B4/B5 populated it,
    so this control is what proved the guard could fail at all before the
    live assertion had data."""
    group = tmp_path / "writing-python"
    group.mkdir()
    (group / "SKILL.md").write_text(
        "---\nname: writing-python\ndescription: async patterns and idioms\n---\n",
        encoding="utf-8",
    )
    retired = [
        {
            "name": "postgres-patterns",
            "group": "writing-python",
            "triggers": ["asyncpg", "migrations"],
        }
    ]

    missing = _missing_triggers(retired, tmp_path)

    assert missing == [
        "writing-python: postgres-patterns — missing "
        "'postgres-patterns', 'asyncpg', 'migrations'"
    ]


def test_a_description_that_absorbed_the_phrases_passes(tmp_path: Path) -> None:
    """The other half of the control: the guard must go quiet once the group
    actually carries the retired skill's trigger words."""
    group = tmp_path / "writing-python"
    group.mkdir()
    (group / "SKILL.md").write_text(
        "---\nname: writing-python\ndescription: asyncpg, migrations and "
        "everything postgres-patterns used to answer\n---\n",
        encoding="utf-8",
    )
    retired = [
        {
            "name": "postgres-patterns",
            "group": "writing-python",
            "triggers": ["asyncpg", "migrations"],
        }
    ]

    assert _missing_triggers(retired, tmp_path) == []


def test_a_retirement_pointing_at_a_missing_group_is_caught(tmp_path: Path) -> None:
    """f7b could name a group it never created; an absent SKILL.md reads as an
    empty description, so every phrase is reported rather than skipped."""
    retired = [{"name": "x", "group": "never-made", "triggers": ["thing"]}]

    assert _missing_triggers(retired, tmp_path) == [
        "never-made: x — missing 'x', 'thing'"
    ]


def test_every_retired_skill_is_still_reachable_by_description() -> None:
    """The live guard — load-bearing since f7b's B4/B5 filed the 24
    retirements (`f70d924d8` + `2c9d9e145`); the fixtures above are the
    RED/GREEN proof pair."""
    retired = json.loads(_RETIRED.read_text(encoding="utf-8"))["retired"]

    assert _missing_triggers(retired, _REPO_ROOT / ".claude/skills") == []
