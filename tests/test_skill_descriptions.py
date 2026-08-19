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
    offenders: list[str] = []
    for skill in sorted(iter_repo_files(suffix="SKILL.md", under=".claude/skills")):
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

    assert offenders == [], (
        "SKILL.md frontmatter does not parse as YAML — quote the value if it "
        "contains a colon:\n" + "\n".join(offenders)
    )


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
        phrases = [name]
        if isinstance(triggers, list):
            phrases += [str(trigger) for trigger in triggers]
        absent = [phrase for phrase in phrases if phrase.lower() not in description]
        if absent:
            missing.append(
                f"{group}: {name} — missing "
                + ", ".join(f"'{phrase}'" for phrase in absent)
            )
    return missing


def test_a_retired_skill_whose_phrases_vanished_is_caught(tmp_path: Path) -> None:
    """RED FIXTURE (C11) — `retired` is EMPTY until f7b, so the live assertion
    below is vacuous by construction and this control is what proves the guard
    can fail at all."""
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
    """The live guard. Vacuous today (`retired` is empty) and load-bearing the
    moment f7b files its first retirement — which is why the fixtures above
    carry the proof."""
    retired = json.loads(_RETIRED.read_text(encoding="utf-8"))["retired"]

    assert _missing_triggers(retired, _REPO_ROOT / ".claude/skills") == []
