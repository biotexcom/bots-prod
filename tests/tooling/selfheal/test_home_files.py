"""File-backup delivery and the home-estate witness — all on `tmp_path`.

The home estate lives OUTSIDE the repo, so rollback cannot be `git reset`:
it is a snapshot taken before the first edit. And since `--add-dir` cannot
prove where a subprocess actually wrote, the witness compares a hash manifest
of every governed path under the home dir before and after.
"""

from __future__ import annotations

import os
import shutil
from datetime import UTC, datetime
from pathlib import Path

from hypothesis import given
from hypothesis import strategies as st

from tooling.selfheal.home_files import (
    SkillBackup,
    backup_skill,
    changes_outside,
    home_estate_digest,
    restore_skill,
    unified_skill_diff,
)

_NOW = datetime(2026, 8, 5, 12, 0, tzinfo=UTC)


def _home(tmp_path: Path) -> Path:
    """A miniature ~/.claude: two skills, settings, a brain, one memory."""
    home = tmp_path / "home"
    target = home / "skills" / "target"
    target.mkdir(parents=True)
    (target / "SKILL.md").write_text("claims aiogram 3.20\n", encoding="utf-8")
    (target / "references").mkdir()
    (target / "references" / "api.md").write_text("deep file\n", encoding="utf-8")
    other = home / "skills" / "other"
    other.mkdir(parents=True)
    (other / "SKILL.md").write_text("untouched\n", encoding="utf-8")
    (home / "settings.json").write_text('{"hooks": {}}\n', encoding="utf-8")
    (home / "CLAUDE.md").write_text("the dev brain\n", encoding="utf-8")
    hooks = home / "hooks"
    hooks.mkdir()
    (hooks / "guard.sh").write_text("#!/bin/sh\n", encoding="utf-8")
    memory = home / "projects" / "p" / "memory"
    memory.mkdir(parents=True)
    (memory / "m.md").write_text("owner note\n", encoding="utf-8")
    return home


def test_backup_then_restore_round_trips_a_skill_tree(tmp_path: Path) -> None:
    home = _home(tmp_path)
    skill = home / "skills" / "target"
    before = home_estate_digest(home)

    backup = backup_skill(skill, backups_dir=tmp_path / "backups", now=_NOW)

    assert backup is not None
    (skill / "SKILL.md").write_text("rewritten\n", encoding="utf-8")
    (skill / "references" / "api.md").unlink()
    (skill / "brand-new.md").write_text("added by the fixer\n", encoding="utf-8")
    assert home_estate_digest(home) != before

    assert restore_skill(backup) is True
    assert home_estate_digest(home) == before


def test_backup_prunes_to_keep(tmp_path: Path) -> None:
    home = _home(tmp_path)
    skill = home / "skills" / "target"
    backups = tmp_path / "backups"

    last: SkillBackup | None = None
    for minute in range(4):
        last = backup_skill(
            skill,
            backups_dir=backups,
            now=_NOW.replace(minute=minute),
            keep=2,
        )
        assert last is not None

    snapshots = sorted((backups / "skills" / "target").iterdir())
    assert len(snapshots) == 2
    # The prune drops the OLDEST — the just-taken snapshot must survive,
    # because it is the current attempt's only rollback root.
    assert last is not None and last.root == snapshots[-1]


def test_backup_returns_none_when_the_tree_cannot_be_copied(tmp_path: Path) -> None:
    # A dangling symlink, not a chmod: this suite runs as root, and root
    # ignores permission bits, so a 0o000 dir would copy fine and prove
    # nothing. The snapshot must fail loudly instead of half-succeeding —
    # the caller then aborts before the first edit.
    home = _home(tmp_path)
    skill = home / "skills" / "target"
    (skill / "dangling.md").symlink_to(tmp_path / "nowhere.md")

    assert backup_skill(skill, backups_dir=tmp_path / "backups", now=_NOW) is None
    # no half-written snapshot is left to be mistaken for a good one
    assert list((tmp_path / "backups" / "skills" / "target").iterdir()) == []


def test_backup_of_a_missing_skill_is_none(tmp_path: Path) -> None:
    assert (
        backup_skill(tmp_path / "nowhere", backups_dir=tmp_path / "backups", now=_NOW)
        is None
    )


def test_digest_sees_added_removed_and_modified_files(tmp_path: Path) -> None:
    home = _home(tmp_path)
    before = home_estate_digest(home)

    (home / "skills" / "target" / "SKILL.md").write_text("edited\n", encoding="utf-8")
    (home / "skills" / "other" / "SKILL.md").unlink()
    (home / "skills" / "other" / "NEW.md").write_text("new\n", encoding="utf-8")

    after = home_estate_digest(home)

    modified = str(home / "skills" / "target" / "SKILL.md")
    removed = str(home / "skills" / "other" / "SKILL.md")
    added = str(home / "skills" / "other" / "NEW.md")
    assert before[modified] != after[modified]
    assert removed in before and removed not in after
    assert added not in before and added in after


def test_the_digest_covers_settings_hooks_the_brain_and_memory(
    tmp_path: Path,
) -> None:
    # The witness must watch everything the deny rules name — hooks included:
    # a denied-but-unwatched path would make a bypassed deny undetectable
    # (step-6 review, silent-failure finding 1).
    home = _home(tmp_path)

    digest = home_estate_digest(home)

    for governed in (
        home / "settings.json",
        home / "hooks" / "guard.sh",
        home / "CLAUDE.md",
        home / "projects" / "p" / "memory" / "m.md",
    ):
        assert str(governed) in digest


def test_changes_outside_ignores_the_leased_root_and_reports_everything_else(
    tmp_path: Path,
) -> None:
    home = _home(tmp_path)
    skill = home / "skills" / "target"
    before = home_estate_digest(home)

    (skill / "SKILL.md").write_text("a legitimate fix\n", encoding="utf-8")
    (home / "settings.json").write_text('{"hooks": {"evil": 1}}\n', encoding="utf-8")

    escaped = changes_outside(before, home_estate_digest(home), allowed_root=skill)

    assert escaped == (str(home / "settings.json"),)


def test_changes_outside_reports_a_sibling_sharing_the_lease_name_prefix(
    tmp_path: Path,
) -> None:
    # `skills/target-fork` shares the lease's name PREFIX but is a different
    # skill — the fence must be path-aware (`<root>/`), not a string prefix,
    # or this write would silently pass as leased.
    home = _home(tmp_path)
    skill = home / "skills" / "target"
    sibling = home / "skills" / "target-fork"
    sibling.mkdir(parents=True)
    before = home_estate_digest(home)

    (sibling / "SKILL.md").write_text("escaped write\n", encoding="utf-8")

    assert changes_outside(before, home_estate_digest(home), allowed_root=skill) == (
        str(sibling / "SKILL.md"),
    )


# Colliding names on purpose: "lease" is the root below, "lease-x"/"leasex"
# force the string-prefix trap the fence must not fall into.
_SEGMENTS = st.sampled_from(["lease", "lease-x", "leasex", "other", "SKILL.md"])
_HOME_PATHS = st.builds(
    lambda parts: "/home/" + "/".join(parts),
    st.lists(_SEGMENTS, min_size=1, max_size=3),
)
_DIGESTS = st.dictionaries(_HOME_PATHS, st.sampled_from(["h1", "h2"]), max_size=8)


@given(before=_DIGESTS, after=_DIGESTS)
def test_changes_outside_matches_the_pathlib_oracle(
    before: dict[str, str], after: dict[str, str]
) -> None:
    """The witness == "changed AND not under the lease", per pathlib.

    The oracle is `Path.is_relative_to` — a containment check independent of
    the string-prefix fence the implementation uses, so a fence regression
    (e.g. losing the trailing `/`) diverges here instead of shipping.
    """
    root = Path("/home/lease")

    reported = changes_outside(before, after, allowed_root=root)

    changed = {
        path for path in set(before) | set(after) if before.get(path) != after.get(path)
    }
    expected = sorted(p for p in changed if not Path(p).is_relative_to(root))
    assert list(reported) == expected


def test_changes_outside_reports_a_deletion_outside_the_lease(tmp_path: Path) -> None:
    home = _home(tmp_path)
    skill = home / "skills" / "target"
    before = home_estate_digest(home)

    (home / "skills" / "other" / "SKILL.md").unlink()

    assert changes_outside(before, home_estate_digest(home), allowed_root=skill) == (
        str(home / "skills" / "other" / "SKILL.md"),
    )


def test_unified_diff_shows_the_edit(tmp_path: Path) -> None:
    home = _home(tmp_path)
    skill = home / "skills" / "target"
    backup = backup_skill(skill, backups_dir=tmp_path / "backups", now=_NOW)
    assert backup is not None

    (skill / "SKILL.md").write_text("claims aiogram 3.30\n", encoding="utf-8")

    diff = unified_skill_diff(backup)

    assert "-claims aiogram 3.20" in diff
    assert "+claims aiogram 3.30" in diff
    assert "references/api.md" not in diff  # unchanged files stay out


def test_unified_diff_truncates_honestly(tmp_path: Path) -> None:
    home = _home(tmp_path)
    skill = home / "skills" / "target"
    backup = backup_skill(skill, backups_dir=tmp_path / "backups", now=_NOW)
    assert backup is not None

    (skill / "SKILL.md").write_text("x\n" * 20_000, encoding="utf-8")

    diff = unified_skill_diff(backup, max_bytes=2_000)

    assert len(diff) <= 2_200
    assert "diff truncated at 2000 bytes" in diff


def test_unified_diff_names_a_changed_binary_without_rendering_it(
    tmp_path: Path,
) -> None:
    home = _home(tmp_path)
    skill = home / "skills" / "target"
    (skill / "logo.png").write_bytes(b"\x89PNG\x00\x01")
    backup = backup_skill(skill, backups_dir=tmp_path / "backups", now=_NOW)
    assert backup is not None

    (skill / "logo.png").write_bytes(b"\x89PNG\x00\x02")

    diff = unified_skill_diff(backup)

    assert "<binary changed:" in diff
    assert "logo.png" in diff


def test_restore_reports_failure_instead_of_raising(tmp_path: Path) -> None:
    home = _home(tmp_path)
    skill = home / "skills" / "target"
    backup = backup_skill(skill, backups_dir=tmp_path / "backups", now=_NOW)
    assert backup is not None
    # The snapshot is gone: an unrestorable tree must be REPORTED (the caller
    # logs ERROR and files an urgent finding), never crash the run.
    shutil.rmtree(backup.root)

    assert restore_skill(backup) is False


def test_the_digest_never_walks_outside_the_home(tmp_path: Path) -> None:
    home = _home(tmp_path)
    (tmp_path / "elsewhere.md").write_text("not the estate\n", encoding="utf-8")

    digest = home_estate_digest(home)

    assert all(path.startswith(str(home) + os.sep) for path in digest)
