"""Package + memory registry and the D23 update lane (design §H).

Three estate populations that no repo grep can see: the installed Claude Code
plugins, the CLI binary itself, and the memory files under
`~/.claude/projects/*/memory/`. Each gets an `artifacts` passport row so the
rest of the machine can reason about it.

Drift against a marketplace clone becomes an owner-review PROPOSAL. The
auto-apply lane covers EVERY marketplace (owner widened it from
official-only in-chat 2026-07-25) but stays dormant while `state.doors` is
closed (D27.2) — nothing autonomous operates mid-construction. A plugin
that carries user data (`_PLUGIN_DATA_DIRS`) is snapshotted BEFORE its
update; a failed snapshot skips the update, never risks the data. Every
subprocess is `check=False` + timeout + fail-soft: a package check never
fails the run.
"""

from __future__ import annotations

import json
import re
import shutil
import sqlite3
import subprocess
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import asyncpg
import structlog

from tooling.selfheal.model import FoundBy, Kind, RepairStatus, RotSpeed, World
from tooling.selfheal.store import ArtifactSeed, RepairSeed, SelfhealStore

logger = structlog.get_logger(__name__)

#: The synthetic registry key of the CLI itself (not a file path, by design).
CLI_PACKAGE_PATH = "package:claude-code-cli"

#: User-data homes that must be snapshotted before their plugin updates.
_PLUGIN_DATA_DIRS: dict[str, Path] = {
    "claude-mem@thedotmack": Path.home() / ".claude-mem",
}

#: Snapshots kept per plugin — enough to step back past one bad update.
_SNAPSHOTS_KEPT = 2

_SUBPROCESS_TIMEOUT_S = 120
#: `claude plugin marketplace update` refreshes every clone sequentially.
_MARKETPLACE_REFRESH_TIMEOUT_S = 300
_VERSION = re.compile(r"(\d+\.\d+\.\d+)")


@dataclass(frozen=True, slots=True)
class PluginInfo:
    """One installed plugin as `installed_plugins.json` (v2) records it."""

    plugin_id: str
    version: str
    install_path: str
    git_sha: str | None
    scope: str

    @property
    def marketplace(self) -> str:
        """The clone a plugin came from — the part after the `@`."""
        _, _, marketplace = self.plugin_id.partition("@")
        return marketplace

    @property
    def registry_path(self) -> str:
        """Its stable `artifacts.path` key."""
        return f"package:{self.plugin_id}"


@dataclass(frozen=True, slots=True)
class RegistrySummary:
    """What one registry refresh recorded — passport rows only."""

    packages: int = 0
    memories: int = 0


@dataclass(frozen=True, slots=True)
class UpdateSummary:
    """What one propose/apply pass did — proposals and applied updates."""

    proposals: int = 0
    updated: int = 0


@dataclass(frozen=True, slots=True)
class BackupOutcome:
    """Whether an update may proceed, and where the insurance snapshot is.

    The snapshot is deliberately restore-by-hand insurance (an automatic
    restore of a possibly-live data dir is riskier than the failure it
    would fix); recording its path on the update row makes it findable.
    """

    ok: bool
    snapshot: str | None = None


def _run(
    args: list[str], *, cwd: Path | None = None, timeout: int = _SUBPROCESS_TIMEOUT_S
) -> subprocess.CompletedProcess[str]:
    """Run a short local command, `check=False` with a hard timeout.

    It CAN raise — `TimeoutExpired` on the deadline, `OSError` on a missing
    binary — so every caller guards with `except (OSError, SubprocessError)`.
    """
    return subprocess.run(
        args,
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def read_installed_plugins(path: Path) -> tuple[PluginInfo, ...]:
    """Parse the v2 registry file; `()` plus a warning on anything unreadable."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("installed_plugins_unreadable", path=str(path), error=str(exc))
        return ()
    # Shape checks, not exception handling: a `KeyError`/`TypeError` catch here
    # would also swallow one raised deeper in this function.
    entries = raw.get("plugins") if isinstance(raw, dict) else None
    if not isinstance(entries, dict):
        logger.warning("installed_plugins_unexpected_shape", path=str(path))
        return ()

    out: list[PluginInfo] = []
    for plugin_id, records in entries.items():
        if not isinstance(records, list) or not records:
            continue
        record = records[0]
        if not isinstance(record, dict):
            continue
        out.append(
            PluginInfo(
                plugin_id=str(plugin_id),
                version=str(record.get("version", "")),
                install_path=str(record.get("installPath", "")),
                git_sha=(
                    str(record["gitCommitSha"])
                    if record.get("gitCommitSha") is not None
                    else None
                ),
                scope=str(record.get("scope", "")),
            )
        )
    return tuple(out)


def cli_version(claude_bin: str) -> str | None:
    """`claude --version` → the bare version; None when it cannot be read."""
    try:
        proc = _run([claude_bin, "--version"])
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning("cli_version_unreadable", error=str(exc))
        return None
    if proc.returncode != 0:
        logger.warning("cli_version_unreadable", returncode=proc.returncode)
        return None
    match = _VERSION.search(proc.stdout)
    return match.group(1) if match else None


def memory_files(projects_dir: Path) -> tuple[Path, ...]:
    """Every memory file the estate carries, sorted for a stable pass."""
    try:
        return tuple(sorted(projects_dir.glob("*/memory/*.md")))
    except OSError as exc:
        logger.warning("memory_scan_failed", path=str(projects_dir), error=str(exc))
        return ()


def marketplace_drift(clone: Path) -> int | None:
    """Commits the clone is behind its upstream; None when that is unknowable.

    Probed reality: the clones are NOT uniform — `claude-plugins-official`
    has no upstream at all. Per-clone fail-soft (Clarify 9): an unknowable
    clone logs a warning and never fails the run.

    And one of them is not a clone in the first place: it is a plain directory
    inside the owner's own `~/.claude` repo (no `.git`, a `.gcs-sha` beside
    it). Asking git about it walks UP to that repo, so `git fetch origin`
    reported the owner's personal repo as a broken remote at every run. The
    two facts are different and only one is ours: a dead remote is a repair, a
    directory installed some other way is a fact about the install. This
    checks before it asks, so the machine never offers to repair the owner's
    own estate.
    """
    if not (clone / ".git").exists():
        logger.info("marketplace_not_a_checkout", clone=str(clone))
        return None
    try:
        fetched = _run(["git", "fetch", "origin"], cwd=clone)
        if fetched.returncode != 0:
            # Stale local refs still yield a last-known drift below, but a
            # silently dead fetch would freeze that number forever — say so.
            logger.warning(
                "marketplace_fetch_failed",
                clone=str(clone),
                returncode=fetched.returncode,
                stderr=fetched.stderr[:500],
            )
        for ref in ("origin/HEAD", "origin/main", "origin/master"):
            proc = _run(["git", "rev-list", "--count", f"HEAD..{ref}"], cwd=clone)
            if proc.returncode == 0 and proc.stdout.strip().isdigit():
                return int(proc.stdout.strip())
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning("marketplace_drift_failed", clone=str(clone), error=str(exc))
        return None
    logger.warning("marketplace_drift_unknowable", clone=str(clone))
    return None


def plugin_drift(clone: Path, git_sha: str | None) -> int | None:
    """Commits the INSTALLED plugin is behind its marketplace clone's tip.

    Measured `installed-sha..HEAD` inside the clone itself, so it needs NO
    upstream remote — the official clone has none (Claude Code refreshes it
    through its own mechanism, see `refresh_marketplaces`). None when the
    plugin recorded no sha or the clone does not know it; callers fall back
    to `marketplace_drift`.
    """
    if not git_sha:
        return None
    try:
        proc = _run(["git", "rev-list", "--count", f"{git_sha}..HEAD"], cwd=clone)
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning("plugin_drift_failed", clone=str(clone), error=str(exc))
        return None
    if proc.returncode == 0 and proc.stdout.strip().isdigit():
        return int(proc.stdout.strip())
    logger.warning("plugin_drift_unknowable", clone=str(clone), sha=git_sha)
    return None


def refresh_marketplaces(claude_bin: str) -> bool:
    """Pull every marketplace clone from its source before measuring drift.

    Without this the clones only move when Claude Code happens to touch
    them, and a Saturday would measure drift against a stale mirror.
    Fail-soft: a dead refresh logs and the pass proceeds on last-known
    clones.
    """
    try:
        proc = _run(
            [claude_bin, "plugin", "marketplace", "update"],
            timeout=_MARKETPLACE_REFRESH_TIMEOUT_S,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning("marketplace_refresh_failed", error=str(exc))
        return False
    if proc.returncode != 0:
        logger.warning(
            "marketplace_refresh_failed",
            returncode=proc.returncode,
            stderr=proc.stderr[:500],
        )
        return False
    return True


def _sqlite_snapshot(src: Path, dest: Path) -> None:
    """A consistent copy of a possibly-live SQLite db (WAL-safe backup API)."""
    src_conn = sqlite3.connect(src)
    dest_conn = sqlite3.connect(dest)
    try:
        src_conn.backup(dest_conn)
    finally:
        src_conn.close()
        dest_conn.close()


def _prune_snapshots(root: Path, *, keep: int) -> None:
    for stale in sorted(p for p in root.iterdir() if p.is_dir())[:-keep]:
        shutil.rmtree(stale, ignore_errors=True)


#: SQLite files (any depth — claude-mem keeps a second live db in chroma/).
_SQLITE_SUFFIXES = (".db", ".sqlite", ".sqlite3")
#: Their transient sidecars — never copied; the backup API folds WAL in.
_SQLITE_SIDECARS = tuple(
    f"{suffix}{side}" for suffix in _SQLITE_SUFFIXES for side in ("-wal", "-shm")
)


def backup_plugin_data(plugin_id: str, *, backups_dir: Path) -> BackupOutcome:
    """Snapshot a plugin's user-data dir before its update.

    Plugins outside `_PLUGIN_DATA_DIRS` carry no user data — nothing to
    lose, ok. A plugin WITH a data dir gets a timestamped snapshot under
    `<backups_dir>/plugin-data/<id>/`. The walk is RECURSIVE and every
    SQLite file at any depth goes through the backup API — claude-mem's
    chroma/ holds a second live db, and a raw copy of a WAL db can be
    torn; sidecars are skipped, everything else is copied as-is. A failed
    snapshot returns ok=False — the caller MUST skip the update. The
    snapshot is MANUAL-restore insurance (nothing auto-restores it); its
    path rides the update ledger row so an operator can find it.
    """
    data_dir = _PLUGIN_DATA_DIRS.get(plugin_id)
    if data_dir is None:
        return BackupOutcome(ok=True)
    if not data_dir.is_dir():
        logger.warning("plugin_data_dir_missing", plugin=plugin_id, path=str(data_dir))
        return BackupOutcome(ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S-%f")
    home = backups_dir / "plugin-data" / plugin_id
    dest = home / stamp
    try:
        dest.mkdir(parents=True, exist_ok=True)
        for item in sorted(data_dir.rglob("*")):
            target = dest / item.relative_to(data_dir)
            if item.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            elif item.name.endswith(_SQLITE_SIDECARS):
                continue
            elif item.suffix in _SQLITE_SUFFIXES:
                _sqlite_snapshot(item, target)
            else:
                shutil.copy2(item, target)
    except (OSError, sqlite3.Error) as exc:
        logger.warning("plugin_data_backup_failed", plugin=plugin_id, error=str(exc))
        shutil.rmtree(dest, ignore_errors=True)
        return BackupOutcome(ok=False)
    try:
        _prune_snapshots(home, keep=_SNAPSHOTS_KEPT)
    except OSError as exc:
        # The snapshot itself is good — a failed prune must not skip the
        # update, and must never escape (a package check never fails the run).
        logger.warning("plugin_snapshot_prune_failed", plugin=plugin_id, error=str(exc))
    logger.info("plugin_data_backed_up", plugin=plugin_id, dest=str(dest))
    return BackupOutcome(ok=True, snapshot=str(dest))


def _validate_plugin(claude_bin: str, install_path: str) -> bool:
    """The post-update smoke test — `claude plugin validate --strict`."""
    try:
        proc = _run([claude_bin, "plugin", "validate", install_path, "--strict"])
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning("plugin_validate_failed", error=str(exc))
        return False
    return proc.returncode == 0


async def refresh_package_registry(
    pool: asyncpg.Pool,
    store: SelfhealStore,
    *,
    plugins_dir: Path,
    projects_dir: Path,
    claude_bin: str,
    run_id: int,
) -> RegistrySummary:
    """Give every plugin, the CLI and every memory file a passport row."""
    logger.info("packages_refresh_started", run_id=run_id)
    plugins = read_installed_plugins(plugins_dir / "installed_plugins.json")
    for plugin in plugins:
        name, _, _ = plugin.plugin_id.partition("@")
        await store.upsert_artifact(
            ArtifactSeed(
                path=plugin.registry_path,
                world=World.DEV,
                kind=Kind.PACKAGE,
                category="plugin",
                subject=name,
                rot_speed=RotSpeed.FAST,
                verified_version=plugin.version,
                meta={
                    "install_path": plugin.install_path,
                    "git_sha": plugin.git_sha,
                    "scope": plugin.scope,
                    "marketplace": plugin.marketplace,
                },
            )
        )

    version = cli_version(claude_bin)
    if version is None:
        logger.warning("cli_version_missing", run_id=run_id)
    await store.upsert_artifact(
        ArtifactSeed(
            path=CLI_PACKAGE_PATH,
            world=World.DEV,
            kind=Kind.PACKAGE,
            category="cli",
            subject="Claude Code CLI",
            rot_speed=RotSpeed.FAST,
            verified_version=version,
        )
    )

    memories = memory_files(projects_dir)
    for memory in memories:
        await store.upsert_artifact(
            ArtifactSeed(
                path=str(memory),
                world=World.DEV,
                kind=Kind.MEMORY,
                category="memory",
                subject=memory.stem,
                rot_speed=RotSpeed.FAST,
            )
        )

    summary = RegistrySummary(packages=len(plugins) + 1, memories=len(memories))
    logger.info(
        "packages_refresh_completed",
        run_id=run_id,
        packages=summary.packages,
        memories=summary.memories,
    )
    return summary


async def _apply_update(
    store: SelfhealStore,
    *,
    plugin: PluginInfo,
    drift: int,
    claude_bin: str,
    run_id: int,
    snapshot: str | None = None,
) -> bool:
    """Update one plugin, smoke-test it, roll back when it goes red (D23).

    `snapshot` is the pre-update data snapshot's path (when the plugin has
    one) — recorded on BOTH outcomes so a manual restore never starts with
    an archaeology dig.
    """
    try:
        updated = _run([claude_bin, "plugin", "update", plugin.plugin_id])
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning(
            "package_update_errored", plugin=plugin.plugin_id, error=str(exc)
        )
        return False
    if updated.returncode != 0:
        logger.warning(
            "package_update_failed",
            plugin=plugin.plugin_id,
            returncode=updated.returncode,
        )
        return False

    if _validate_plugin(claude_bin, plugin.install_path):
        await store.record_package_update(
            package=plugin.registry_path,
            from_version=plugin.version,
            to_version=None,
            from_sha=plugin.git_sha,
            to_sha=None,
            verified_by="claude plugin validate --strict",
            outcome="held",
            run_id=run_id,
            meta={
                "drift": drift,
                "marketplace": plugin.marketplace,
                "data_snapshot": snapshot,
            },
        )
        logger.info("package_update_held", plugin=plugin.plugin_id, drift=drift)
        return True

    # Bounded auto-rollback: best-effort re-install from the marketplace
    # clone (NOT sha-pinned — the CLI installs whatever the clone holds, so
    # this may re-fetch the same drifted code), else disable the plugin.
    reinstalled = disabled = False
    try:
        install = _run([claude_bin, "plugin", "install", plugin.plugin_id])
        reinstalled = install.returncode == 0
        if not reinstalled:
            disable = _run([claude_bin, "plugin", "disable", plugin.plugin_id])
            disabled = disable.returncode == 0
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning(
            "package_rollback_errored", plugin=plugin.plugin_id, error=str(exc)
        )
    if not reinstalled and not disabled:
        # The last-resort safety net failed too: the plugin is live in an
        # unknown state — louder than a routine rolled_back warning.
        logger.error("package_rollback_unrecovered", plugin=plugin.plugin_id)
    await store.record_package_update(
        package=plugin.registry_path,
        from_version=plugin.version,
        to_version=None,
        from_sha=plugin.git_sha,
        to_sha=None,
        verified_by="claude plugin validate --strict",
        outcome="rolled_back",
        run_id=run_id,
        meta={
            "drift": drift,
            "marketplace": plugin.marketplace,
            "reinstalled": reinstalled,
            "disabled": disabled,
            "data_snapshot": snapshot,
        },
    )
    logger.warning(
        "package_update_rolled_back", plugin=plugin.plugin_id, data_snapshot=snapshot
    )
    return False


async def propose_updates(
    pool: asyncpg.Pool,
    store: SelfhealStore,
    *,
    plugins_dir: Path,
    run_id: int,
    doors: str,
    claude_bin: str,
    backups_dir: Path,
) -> UpdateSummary:
    """Turn plugin drift into proposals; auto-apply only behind open doors."""
    logger.info("packages_propose_started", run_id=run_id, doors=doors)
    refresh_marketplaces(claude_bin)
    plugins = read_installed_plugins(plugins_dir / "installed_plugins.json")
    drift_by_clone: dict[str, int | None] = {}

    proposals = 0
    updated = 0
    for plugin in plugins:
        clone = plugin.marketplace
        clone_path = plugins_dir / "marketplaces" / clone
        # Preferred measure: the installed sha against the refreshed clone's
        # tip — works for every marketplace, remote or not. Fallback: the
        # clone against its own upstream (pre-2026-07-25 behaviour).
        drift = plugin_drift(clone_path, plugin.git_sha)
        # The two measures are NOT the same number — tag which one produced
        # this row, since refresh-in-place lets a fallback reading overwrite
        # a per-plugin one on a later run.
        measured_by = "installed_sha"
        if drift is None:
            if clone not in drift_by_clone:
                drift_by_clone[clone] = marketplace_drift(clone_path)
            drift = drift_by_clone[clone]
            measured_by = "clone_upstream"
        if not drift:  # None (unknowable) or 0 (current)
            continue

        logger.info(
            "package_drift_detected",
            run_id=run_id,
            plugin=plugin.plugin_id,
            drift=drift,
            measured_by=measured_by,
        )
        # The seed_key is the plugin identity ALONE: baking the drift count in
        # minted a fresh "new" proposal every run as the count grew (owner
        # dedup pass 2026-07-25 retired two such clones).
        seed_key = f"pkg-{plugin.plugin_id}"
        evidence = (
            f"{plugin.plugin_id} is {drift} commit(s) behind its "
            f"{clone} marketplace clone (installed version "
            f"{plugin.version}). Review and update, or pin it."
        )
        inserted = await store.insert_repair_seed(
            RepairSeed(
                seed_key=seed_key,
                found_by=FoundBy.CHECKER,
                repair_class="package_stale",
                red_evidence=evidence,
                status=RepairStatus.PROPOSAL,
                artifact_path=plugin.registry_path,
                meta={
                    "run_id": run_id,
                    "drift": drift,
                    "marketplace": clone,
                    "measured_by": measured_by,
                },
            )
        )
        if inserted is not None:
            proposals += 1
        else:
            await store.refresh_repair_seed(
                seed_key=seed_key,
                red_evidence=evidence,
                meta_patch={
                    "run_id": run_id,
                    "drift": drift,
                    "measured_by": measured_by,
                },
            )

        if doors != "open":
            continue
        backup = backup_plugin_data(plugin.plugin_id, backups_dir=backups_dir)
        if not backup.ok:
            logger.warning(
                "package_update_skipped_backup_failed", plugin=plugin.plugin_id
            )
            continue
        if await _apply_update(
            store,
            plugin=plugin,
            drift=drift,
            claude_bin=claude_bin,
            run_id=run_id,
            snapshot=backup.snapshot,
        ):
            updated += 1
            # The applied-and-validated update resolves this seed's own
            # proposal row — otherwise it would sit "N behind" forever.
            await store.resolve_repair_seed(
                seed_key=seed_key,
                action=(
                    f"auto-updated by run {run_id}; validated by "
                    "'claude plugin validate --strict'"
                ),
            )

    summary = UpdateSummary(proposals=proposals, updated=updated)
    logger.info(
        "packages_propose_completed",
        run_id=run_id,
        proposals=proposals,
        updated=updated,
    )
    return summary
