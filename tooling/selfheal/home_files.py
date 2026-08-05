"""Delivery and rollback for the estate that lives OUTSIDE the repository.

Global skills sit under `~/.claude/skills`, so the git conveyor cannot carry
them: there is no branch to land, no diff to scope, nothing to revert. This
module is the substitute for all three —

* `backup_skill` is the rollback (a snapshot taken BEFORE the first edit; a
  failed snapshot must abort the attempt, never risk the tree — the
  `packages.py::backup_plugin_data` law),
* `home_estate_digest` + `changes_outside` are the WITNESS: `--add-dir` and
  the deny rules cannot see what a subprocess writes indirectly (the CLI docs
  say so outright), so every governed path under the home dir
  (`_WITNESS_GLOBS`) is hashed before and after and any change outside the
  leased skill is a lease violation,
* `unified_skill_diff` is what the verifier judges, standing in for the
  `git diff` a repo repair would hand it.

Nothing here raises: every function reports its failure to the caller, which
owns the decision to abort, restore, or fail the attempt.
"""

from __future__ import annotations

import difflib
import hashlib
import shutil
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import structlog

logger = structlog.get_logger(__name__)

#: The out-of-repo estate's root. The ONE spelling — `ConductorConfig`'s
#: defaults and `HomeContext.home` both read it, so a future move of the
#: home dir cannot leave the two disagreeing (step-6 review, type-design
#: finding 10).
HOME_CLAUDE_DIR = Path.home() / ".claude"

#: What the witness watches under the home dir. Every governed thing an
#: escaping fixer could reach: its own and other skills, the settings the
#: owner alone may touch, the HOOKS (the deny rules name them — the witness
#: must watch everything they name, or a bypassed deny goes undetected),
#: the dev brain, and the owner's memory notes.
_WITNESS_GLOBS = (
    "skills/**/*",
    "settings.json",
    "settings.local.json",
    "hooks/**/*",
    "CLAUDE.md",
    "*.md",
    "projects/*/memory/*.md",
)
_READ_CHUNK = 64 * 1024


@dataclass(frozen=True, slots=True)
class SkillBackup:
    """One snapshot of a live skill dir, and the dir it was taken from."""

    root: Path
    artifact: Path


def _snapshot_stamp(now: datetime) -> str:
    return now.strftime("%Y%m%d-%H%M%S-%f")


def backup_skill(
    artifact: Path, *, backups_dir: Path, now: datetime, keep: int = 2
) -> SkillBackup | None:
    """Snapshot a skill dir before it is edited; None when that failed.

    None is the ABORT signal: an unbacked tree is never edited, because a red
    verdict would then have nothing to roll back to. Keeps the newest `keep`
    snapshots per skill under `<backups_dir>/skills/<name>/`.
    """
    if not artifact.is_dir():
        logger.warning("skill_backup_source_missing", path=str(artifact))
        return None
    home = backups_dir / "skills" / artifact.name
    dest = home / _snapshot_stamp(now)
    try:
        shutil.copytree(artifact, dest)
    except OSError as exc:
        logger.warning("skill_backup_failed", path=str(artifact), error=str(exc))
        shutil.rmtree(dest, ignore_errors=True)
        return None
    try:
        for stale in sorted(p for p in home.iterdir() if p.is_dir())[:-keep]:
            shutil.rmtree(stale, ignore_errors=True)
    except OSError as exc:
        # The snapshot itself is good — a failed prune must never block a fix.
        logger.warning("skill_snapshot_prune_failed", path=str(home), error=str(exc))
    logger.info("skill_backed_up", path=str(artifact), snapshot=str(dest))
    return SkillBackup(root=dest, artifact=artifact)


def restore_skill(backup: SkillBackup) -> bool:
    """Put the snapshot back byte for byte; False when it could not be done.

    False is the loudest outcome this module has: the caller logs ERROR and
    opens an urgent finding, because a half-restored skill is worse than a
    failed fix.
    """
    try:
        shutil.rmtree(backup.artifact, ignore_errors=True)
        shutil.copytree(backup.root, backup.artifact)
    except OSError as exc:
        logger.error(
            "skill_restore_failed",
            path=str(backup.artifact),
            snapshot=str(backup.root),
            error=str(exc),
        )
        return False
    logger.info("skill_restored", path=str(backup.artifact), snapshot=str(backup.root))
    return True


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(_READ_CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


def _witnessed_files(home: Path) -> Iterator[Path]:
    for pattern in _WITNESS_GLOBS:
        for path in home.glob(pattern):
            if path.is_file():
                yield path


def home_estate_digest(home: Path) -> dict[str, str]:
    """`{absolute path: sha256}` for every governed file under `home`.

    A missing file is simply ABSENT from the map, so a deletion reads as a
    change just like an edit does. An unreadable file is skipped with a
    warning rather than raising — the witness must survive a hostile tree.
    """
    digest: dict[str, str] = {}
    for path in _witnessed_files(home):
        try:
            digest[str(path)] = _sha256(path)
        except OSError as exc:
            logger.warning("home_digest_unreadable", path=str(path), error=str(exc))
    return digest


def changes_outside(
    before: Mapping[str, str], after: Mapping[str, str], *, allowed_root: Path
) -> tuple[str, ...]:
    """Paths that changed OUTSIDE the leased root — added, removed or edited.

    Deliberately blunt: unrelated home churn (the owner editing a memory file
    mid-run) reads as a violation. A false positive costs one restored attempt
    and a loud log naming the paths; a false negative is an ungoverned write.
    """
    fence = str(allowed_root) + "/"
    touched = {
        path for path in set(before) | set(after) if before.get(path) != after.get(path)
    }
    return tuple(
        sorted(
            path
            for path in touched
            if path != str(allowed_root) and not path.startswith(fence)
        )
    )


def _read_lines(path: Path) -> list[str] | None:
    """Text lines, or None when the file is binary or unreadable."""
    try:
        return path.read_text(encoding="utf-8").splitlines(keepends=True)
    except (OSError, UnicodeDecodeError):
        return None


def unified_skill_diff(backup: SkillBackup, *, max_bytes: int = 60_000) -> str:
    """What the fixer changed, as the verifier reads it.

    Truncation is HONEST — the marker says how much was cut, so a verifier is
    never shown a partial diff that looks whole. A file that cannot be
    rendered as text is named, not dumped.
    """
    chunks: list[str] = []
    paths = {
        p.relative_to(backup.root) for p in backup.root.rglob("*") if p.is_file()
    } | {
        p.relative_to(backup.artifact)
        for p in backup.artifact.rglob("*")
        if p.is_file()
    }
    for rel in sorted(paths):
        old_path, new_path = backup.root / rel, backup.artifact / rel
        old = _read_lines(old_path) if old_path.is_file() else []
        new = _read_lines(new_path) if new_path.is_file() else []
        if old is None or new is None:
            try:
                changed = (
                    not old_path.is_file()
                    or not new_path.is_file()
                    or (_sha256(old_path) != _sha256(new_path))
                )
            except OSError:
                # `_read_lines` failed on a READ error, not binary content —
                # honor the module's "nothing here raises" contract and name
                # the file instead of crashing the verifier's diff.
                chunks.append(f"<binary, unreadable: {rel}>\n")
                continue
            if changed:
                chunks.append(f"<binary changed: {rel}>\n")
            continue
        if old == new:
            continue
        chunks.extend(
            difflib.unified_diff(old, new, fromfile=f"a/{rel}", tofile=f"b/{rel}", n=3)
        )
    diff = "".join(chunks)
    if len(diff) <= max_bytes:
        return diff
    return f"{diff[:max_bytes]}\n… (diff truncated at {max_bytes} bytes)\n"
