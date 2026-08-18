from __future__ import annotations

import json
import sqlite3
import subprocess
from pathlib import Path

import asyncpg
import pytest
import pytest_asyncio
import structlog

from tooling.selfheal import packages
from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.packages import (
    BackupOutcome,
    backup_plugin_data,
    cli_version,
    marketplace_drift,
    memory_files,
    plugin_drift,
    propose_updates,
    read_installed_plugins,
    refresh_marketplaces,
    refresh_package_registry,
)
from tooling.selfheal.store import SelfhealStore

# Verbatim from the live probe 2026-07-22 (`installed_plugins.json`, v2).
_LIVE_SHAPE = {
    "version": 2,
    "plugins": {
        "skill-creator@claude-plugins-official": [
            {
                "scope": "user",
                "installPath": "/root/.claude/plugins/cache/x/skill-creator/38ae35f",
                "version": "38ae35f99f21",
                "installedAt": "2026-06-27T11:55:35.029Z",
                "lastUpdated": "2026-07-06T12:06:32.703Z",
                "gitCommitSha": "38ae35f99f212cce40bbe6d37b08d98b0fabab78",
            }
        ],
        "context7@context7-marketplace": [
            {
                "scope": "user",
                "installPath": "/root/.claude/plugins/cache/y/context7/aa11bb",
                "version": "1.0.0",
                "installedAt": "2026-06-27T11:55:35.029Z",
                "lastUpdated": "2026-07-06T12:06:32.703Z",
            }
        ],
    },
}


@pytest_asyncio.fixture
async def store(selfheal_pool: asyncpg.Pool) -> SelfhealStore:
    await run_selfheal_migrations(selfheal_pool)
    return SelfhealStore(selfheal_pool)


@pytest.fixture
def plugins_dir(tmp_path: Path) -> Path:
    root = tmp_path / "plugins"
    (root / "marketplaces" / "claude-plugins-official").mkdir(parents=True)
    (root / "marketplaces" / "context7-marketplace").mkdir(parents=True)
    (root / "installed_plugins.json").write_text(json.dumps(_LIVE_SHAPE))
    return root


@pytest.fixture
def projects_dir(tmp_path: Path) -> Path:
    root = tmp_path / "projects"
    (root / "-root" / "memory").mkdir(parents=True)
    (root / "-root" / "memory" / "x.md").write_text("a fact")
    (root / "-root" / "notmemory").mkdir(parents=True)
    (root / "-root" / "notmemory" / "y.md").write_text("not a memory")
    return root


def test_read_installed_plugins_parses_the_live_v2_shape(plugins_dir: Path) -> None:
    plugins = read_installed_plugins(plugins_dir / "installed_plugins.json")

    by_id = {p.plugin_id: p for p in plugins}
    assert set(by_id) == {
        "skill-creator@claude-plugins-official",
        "context7@context7-marketplace",
    }
    skill_creator = by_id["skill-creator@claude-plugins-official"]
    assert skill_creator.version == "38ae35f99f21"
    assert skill_creator.scope == "user"
    assert skill_creator.git_sha == "38ae35f99f212cce40bbe6d37b08d98b0fabab78"
    # gitCommitSha is optional in the live shape
    assert by_id["context7@context7-marketplace"].git_sha is None


def test_read_installed_plugins_is_fail_soft_on_garbage(tmp_path: Path) -> None:
    broken = tmp_path / "installed_plugins.json"
    broken.write_text("{not json")

    assert read_installed_plugins(broken) == ()


def test_read_installed_plugins_is_fail_soft_on_a_missing_file(tmp_path: Path) -> None:
    assert read_installed_plugins(tmp_path / "nope.json") == ()


@pytest.mark.parametrize(
    "plugins_value",
    [
        {"skill-creator@claude-plugins-official": "not-a-list"},
        {"skill-creator@claude-plugins-official": []},
        {"skill-creator@claude-plugins-official": [42]},
    ],
    ids=["records-not-a-list", "records-empty", "record-not-a-dict"],
)
def test_read_installed_plugins_skips_malformed_but_parseable_shapes(
    tmp_path: Path, plugins_value: object
) -> None:
    # The file is foreign (Claude Code writes it) — a valid-JSON row with the
    # wrong shape one level down must be skipped, never crash the pass.
    target = tmp_path / "installed_plugins.json"
    target.write_text(json.dumps({"version": 2, "plugins": plugins_value}))

    assert read_installed_plugins(target) == ()


def test_cli_version_parses_the_shim_banner(claude_shim: Path) -> None:
    assert cli_version(str(claude_shim)) == "2.1.217"


def test_cli_version_is_none_when_the_binary_fails(
    claude_shim: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CLAUDE_SHIM_MODE", "error")

    assert cli_version(str(claude_shim)) is None


def test_cli_version_is_none_when_the_binary_is_absent(tmp_path: Path) -> None:
    assert cli_version(str(tmp_path / "no-such-binary")) is None


def test_memory_files_finds_memory_dirs_only(projects_dir: Path) -> None:
    found = memory_files(projects_dir)

    assert [p.name for p in found] == ["x.md"]


def test_marketplace_drift_is_none_without_an_upstream(tmp_path: Path) -> None:
    clone = tmp_path / "clone"
    clone.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=clone, check=True)

    assert marketplace_drift(clone) is None


def test_marketplace_drift_is_none_for_a_non_repo(tmp_path: Path) -> None:
    plain = tmp_path / "plain"
    plain.mkdir()

    assert marketplace_drift(plain) is None


async def test_refresh_package_registry_writes_package_and_memory_rows(
    store: SelfhealStore,
    selfheal_pool: asyncpg.Pool,
    plugins_dir: Path,
    projects_dir: Path,
    claude_shim: Path,
) -> None:
    run_id = await store.insert_run(run_type="manual", triggered_by="test")

    summary = await refresh_package_registry(
        selfheal_pool,
        store,
        plugins_dir=plugins_dir,
        projects_dir=projects_dir,
        claude_bin=str(claude_shim),
        run_id=run_id,
    )

    assert summary.packages == 3  # two plugins + the CLI row
    assert summary.memories == 1
    rows = await selfheal_pool.fetch(
        "SELECT path, kind, verified_version, category FROM artifacts ORDER BY path"
    )
    by_path = {r["path"]: r for r in rows}
    assert "package:skill-creator@claude-plugins-official" in by_path
    assert by_path["package:claude-code-cli"]["verified_version"] == "2.1.217"
    assert by_path["package:claude-code-cli"]["kind"] == "package"
    memory_row = by_path[str(projects_dir / "-root" / "memory" / "x.md")]
    assert memory_row["kind"] == "memory"
    assert memory_row["category"] == "memory"


async def test_refresh_keeps_the_cli_row_when_the_version_is_unknown(
    store: SelfhealStore,
    selfheal_pool: asyncpg.Pool,
    plugins_dir: Path,
    projects_dir: Path,
    claude_shim: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CLAUDE_SHIM_MODE", "error")
    run_id = await store.insert_run(run_type="manual", triggered_by="test")

    await refresh_package_registry(
        selfheal_pool,
        store,
        plugins_dir=plugins_dir,
        projects_dir=projects_dir,
        claude_bin=str(claude_shim),
        run_id=run_id,
    )

    version = await selfheal_pool.fetchval(
        "SELECT verified_version FROM artifacts WHERE path = 'package:claude-code-cli'"
    )
    assert version is None


async def test_refresh_package_registry_is_idempotent(
    store: SelfhealStore,
    selfheal_pool: asyncpg.Pool,
    plugins_dir: Path,
    projects_dir: Path,
    claude_shim: Path,
) -> None:
    run_id = await store.insert_run(run_type="manual", triggered_by="test")
    kwargs = {
        "plugins_dir": plugins_dir,
        "projects_dir": projects_dir,
        "claude_bin": str(claude_shim),
        "run_id": run_id,
    }

    await refresh_package_registry(selfheal_pool, store, **kwargs)  # type: ignore[arg-type]
    await refresh_package_registry(selfheal_pool, store, **kwargs)  # type: ignore[arg-type]

    assert await selfheal_pool.fetchval("SELECT count(*) FROM artifacts") == 4


async def test_propose_updates_with_doors_closed_never_runs_the_updater(
    store: SelfhealStore,
    selfheal_pool: asyncpg.Pool,
    plugins_dir: Path,
    projects_dir: Path,
    claude_shim: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(packages, "marketplace_drift", lambda clone: 3)
    sentinel = tmp_path / "argv.txt"
    monkeypatch.setenv("CLAUDE_SHIM_SENTINEL", str(sentinel))
    run_id = await store.insert_run(run_type="manual", triggered_by="test")
    await refresh_package_registry(
        selfheal_pool,
        store,
        plugins_dir=plugins_dir,
        projects_dir=projects_dir,
        claude_bin=str(claude_shim),
        run_id=run_id,
    )
    sentinel.unlink(missing_ok=True)  # drop the --version call from the refresh

    summary = await propose_updates(
        selfheal_pool,
        store,
        plugins_dir=plugins_dir,
        run_id=run_id,
        doors="closed",
        claude_bin=str(claude_shim),
        backups_dir=tmp_path / "backups",
    )

    assert summary.proposals == 2
    assert summary.updated == 0
    rows = await selfheal_pool.fetch(
        "SELECT repair_class, status FROM repairs ORDER BY id"
    )
    assert {r["repair_class"] for r in rows} == {"package_stale"}
    assert {r["status"] for r in rows} == {"proposal"}
    # doors closed = clones may refresh, but NO plugin is updated/installed
    calls = sentinel.read_text().splitlines() if sentinel.exists() else []
    assert calls == ["plugin marketplace update"]


async def test_propose_updates_is_idempotent(
    store: SelfhealStore,
    selfheal_pool: asyncpg.Pool,
    plugins_dir: Path,
    projects_dir: Path,
    claude_shim: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(packages, "marketplace_drift", lambda clone: 3)
    run_id = await store.insert_run(run_type="manual", triggered_by="test")
    await refresh_package_registry(
        selfheal_pool,
        store,
        plugins_dir=plugins_dir,
        projects_dir=projects_dir,
        claude_bin=str(claude_shim),
        run_id=run_id,
    )
    kwargs = {
        "plugins_dir": plugins_dir,
        "run_id": run_id,
        "doors": "closed",
        "claude_bin": str(claude_shim),
        "backups_dir": tmp_path / "backups",
    }

    await propose_updates(selfheal_pool, store, **kwargs)  # type: ignore[arg-type]
    second = await propose_updates(selfheal_pool, store, **kwargs)  # type: ignore[arg-type]

    assert second.proposals == 0
    assert await selfheal_pool.fetchval("SELECT count(*) FROM repairs") == 2


async def test_propose_updates_never_proposes_without_drift(
    store: SelfhealStore,
    selfheal_pool: asyncpg.Pool,
    plugins_dir: Path,
    claude_shim: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(packages, "marketplace_drift", lambda clone: 0)
    run_id = await store.insert_run(run_type="manual", triggered_by="test")

    summary = await propose_updates(
        selfheal_pool,
        store,
        plugins_dir=plugins_dir,
        run_id=run_id,
        doors="closed",
        claude_bin=str(claude_shim),
        backups_dir=tmp_path / "backups",
    )

    assert summary.proposals == 0
    assert await selfheal_pool.fetchval("SELECT count(*) FROM repairs") == 0


async def test_propose_updates_tolerates_unknowable_drift(
    store: SelfhealStore,
    selfheal_pool: asyncpg.Pool,
    plugins_dir: Path,
    claude_shim: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # the probed reality: claude-plugins-official has no upstream at all
    monkeypatch.setattr(packages, "marketplace_drift", lambda clone: None)
    run_id = await store.insert_run(run_type="manual", triggered_by="test")

    summary = await propose_updates(
        selfheal_pool,
        store,
        plugins_dir=plugins_dir,
        run_id=run_id,
        doors="closed",
        claude_bin=str(claude_shim),
        backups_dir=tmp_path / "backups",
    )

    assert summary.proposals == 0


async def test_auto_apply_lane_records_a_held_update_when_doors_are_open(
    store: SelfhealStore,
    selfheal_pool: asyncpg.Pool,
    plugins_dir: Path,
    projects_dir: Path,
    claude_shim: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(packages, "marketplace_drift", lambda clone: 3)
    run_id = await store.insert_run(run_type="manual", triggered_by="test")
    await refresh_package_registry(
        selfheal_pool,
        store,
        plugins_dir=plugins_dir,
        projects_dir=projects_dir,
        claude_bin=str(claude_shim),
        run_id=run_id,
    )

    summary = await propose_updates(
        selfheal_pool,
        store,
        plugins_dir=plugins_dir,
        run_id=run_id,
        doors="open",
        claude_bin=str(claude_shim),
        backups_dir=tmp_path / "backups",
    )

    # every marketplace is in the auto-apply lane (owner widened it 2026-07-25)
    assert summary.updated == 2
    rows = await selfheal_pool.fetch("SELECT * FROM package_updates ORDER BY package")
    assert [r["package"] for r in rows] == [
        "package:context7@context7-marketplace",
        "package:skill-creator@claude-plugins-official",
    ]
    assert {r["outcome"] for r in rows} == {"held"}
    assert {r["run_id"] for r in rows} == {run_id}
    # an applied-and-validated update resolves its own proposal row
    seed_rows = await selfheal_pool.fetch(
        "SELECT status, action FROM repairs WHERE repair_class = 'package_stale'"
    )
    assert len(seed_rows) == 2
    assert {r["status"] for r in seed_rows} == {"fixed"}
    assert all("auto-updated by run" in r["action"] for r in seed_rows)


async def test_auto_apply_rolls_back_when_the_smoke_test_fails(
    store: SelfhealStore,
    selfheal_pool: asyncpg.Pool,
    plugins_dir: Path,
    projects_dir: Path,
    claude_shim: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(packages, "marketplace_drift", lambda clone: 3)
    monkeypatch.setattr(packages, "_validate_plugin", lambda *a, **k: False)
    run_id = await store.insert_run(run_type="manual", triggered_by="test")
    await refresh_package_registry(
        selfheal_pool,
        store,
        plugins_dir=plugins_dir,
        projects_dir=projects_dir,
        claude_bin=str(claude_shim),
        run_id=run_id,
    )

    await propose_updates(
        selfheal_pool,
        store,
        plugins_dir=plugins_dir,
        run_id=run_id,
        doors="open",
        claude_bin=str(claude_shim),
        backups_dir=tmp_path / "backups",
    )

    outcomes = await selfheal_pool.fetch("SELECT outcome FROM package_updates")
    assert len(outcomes) == 2  # both plugins tried, both rolled back
    assert {r["outcome"] for r in outcomes} == {"rolled_back"}


async def test_a_hung_update_subprocess_degrades_and_never_fails_the_pass(
    store: SelfhealStore,
    selfheal_pool: asyncpg.Pool,
    plugins_dir: Path,
    claude_shim: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The module contract: a package check never fails the run — even when
    # `claude plugin update` itself hangs to the timeout (proven propagating
    # before the post-work fix).
    def hang(args: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        if "update" in args:
            raise subprocess.TimeoutExpired(args, 120)
        return subprocess.CompletedProcess(args, 0, stdout="", stderr="")

    monkeypatch.setattr(packages, "marketplace_drift", lambda clone: 3)
    monkeypatch.setattr(packages, "_run", hang)
    run_id = await store.insert_run(run_type="manual", triggered_by="test")

    summary = await propose_updates(
        selfheal_pool,
        store,
        plugins_dir=plugins_dir,
        run_id=run_id,
        doors="open",
        claude_bin=str(claude_shim),
        backups_dir=tmp_path / "backups",
    )

    assert summary.updated == 0
    assert await selfheal_pool.fetchval("SELECT count(*) FROM package_updates") == 0


async def test_failed_reinstall_falls_back_to_disable_and_records_both(
    store: SelfhealStore,
    selfheal_pool: asyncpg.Pool,
    plugins_dir: Path,
    claude_shim: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Rollback ladder: reinstall fails -> disable succeeds; the ledger row
    # must say exactly that instead of a blanket "rolled_back".
    def run_by_subcommand(
        args: list[str], **kwargs: object
    ) -> subprocess.CompletedProcess[str]:
        returncode = 1 if "install" in args else 0
        return subprocess.CompletedProcess(args, returncode, stdout="", stderr="")

    monkeypatch.setattr(packages, "marketplace_drift", lambda clone: 3)
    monkeypatch.setattr(packages, "_validate_plugin", lambda *a, **k: False)
    monkeypatch.setattr(packages, "_run", run_by_subcommand)
    run_id = await store.insert_run(run_type="manual", triggered_by="test")

    await propose_updates(
        selfheal_pool,
        store,
        plugins_dir=plugins_dir,
        run_id=run_id,
        doors="open",
        claude_bin=str(claude_shim),
        backups_dir=tmp_path / "backups",
    )

    rows = await selfheal_pool.fetch("SELECT * FROM package_updates")
    assert len(rows) == 2
    for row in rows:
        assert row["outcome"] == "rolled_back"
        assert row["meta"]["reinstalled"] is False
        assert row["meta"]["disabled"] is True


async def test_propose_updates_refreshes_drift_in_place(
    store: SelfhealStore,
    selfheal_pool: asyncpg.Pool,
    plugins_dir: Path,
    projects_dir: Path,
    claude_shim: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A grown drift count updates the existing seed row, never adds a second."""
    monkeypatch.setattr(packages, "marketplace_drift", lambda clone: 3)
    run_id = await store.insert_run(run_type="manual", triggered_by="test")
    await refresh_package_registry(
        selfheal_pool,
        store,
        plugins_dir=plugins_dir,
        projects_dir=projects_dir,
        claude_bin=str(claude_shim),
        run_id=run_id,
    )
    kwargs = {
        "plugins_dir": plugins_dir,
        "run_id": run_id,
        "doors": "closed",
        "claude_bin": str(claude_shim),
        "backups_dir": tmp_path / "backups",
    }
    await propose_updates(selfheal_pool, store, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(packages, "marketplace_drift", lambda clone: 5)
    second = await propose_updates(selfheal_pool, store, **kwargs)  # type: ignore[arg-type]

    assert second.proposals == 0
    rows = await selfheal_pool.fetch(
        "SELECT red_evidence, meta FROM repairs ORDER BY id"
    )
    assert len(rows) == 2
    for row in rows:
        assert "5 commit(s)" in row["red_evidence"]
        assert row["meta"]["drift"] == 5
        # The seed_key is the stable plugin identity — no drift count baked in.
        assert not row["meta"]["seed_key"].split("-")[-1].isdigit()


def _seed_git_repo(repo: Path) -> tuple[str, str]:
    """A two-commit repo; returns (first sha, tip sha)."""
    repo.mkdir()
    env_flags = ["-c", "user.email=t@t", "-c", "user.name=t"]
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    (repo / "a.txt").write_text("one")
    subprocess.run(["git", *env_flags, "add", "a.txt"], cwd=repo, check=True)
    subprocess.run(["git", *env_flags, "commit", "-qm", "one"], cwd=repo, check=True)
    first = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    (repo / "a.txt").write_text("two")
    subprocess.run(["git", *env_flags, "commit", "-aqm", "two"], cwd=repo, check=True)
    tip = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    return first, tip


def test_plugin_drift_counts_installed_sha_to_clone_tip(tmp_path: Path) -> None:
    first, tip = _seed_git_repo(tmp_path / "clone")

    assert plugin_drift(tmp_path / "clone", first) == 1
    assert plugin_drift(tmp_path / "clone", tip) == 0


def test_plugin_drift_is_none_without_a_sha_or_with_an_unknown_one(
    tmp_path: Path,
) -> None:
    _seed_git_repo(tmp_path / "clone")

    assert plugin_drift(tmp_path / "clone", None) is None
    assert plugin_drift(tmp_path / "clone", "0" * 40) is None
    assert plugin_drift(tmp_path / "not-a-repo", "0" * 40) is None


def test_refresh_marketplaces_calls_the_cli_and_is_fail_soft(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[list[str]] = []

    def record(args: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, stdout="", stderr="")

    monkeypatch.setattr(packages, "_run", record)
    assert refresh_marketplaces("claude") is True
    assert calls == [["claude", "plugin", "marketplace", "update"]]

    monkeypatch.setattr(
        packages,
        "_run",
        lambda *a, **k: subprocess.CompletedProcess(a, 1, stdout="", stderr="boom"),
    )
    assert refresh_marketplaces("claude") is False


@pytest.fixture
def mem_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A claude-mem-shaped data dir wired into the backup map."""
    data = tmp_path / "mem-data"
    data.mkdir()
    conn = sqlite3.connect(data / "claude-mem.db")
    conn.execute("CREATE TABLE t (x)")
    conn.execute("INSERT INTO t VALUES (1)")
    conn.commit()
    conn.close()
    (data / "claude-mem.db-wal").write_text("")
    (data / "claude-mem.db-shm").write_text("")
    (data / "backfill.json").write_text("{}")
    # The real ~/.claude-mem keeps a SECOND live sqlite inside chroma/ — the
    # backup must WAL-snapshot it at depth, not raw-copy the directory.
    (data / "chroma").mkdir()
    (data / "chroma" / "segment").write_text("vectors")
    nested = sqlite3.connect(data / "chroma" / "chroma.sqlite3")
    nested.execute("CREATE TABLE v (y)")
    nested.execute("INSERT INTO v VALUES (7)")
    nested.commit()
    nested.close()
    (data / "chroma" / "chroma.sqlite3-wal").write_text("")
    monkeypatch.setitem(packages._PLUGIN_DATA_DIRS, "claude-mem@thedotmack", data)
    return data


def test_backup_plugin_data_snapshots_db_dirs_and_files(
    mem_data_dir: Path, tmp_path: Path
) -> None:
    backups = tmp_path / "backups"

    outcome = backup_plugin_data("claude-mem@thedotmack", backups_dir=backups)

    assert outcome.ok is True
    snapshots = list((backups / "plugin-data" / "claude-mem@thedotmack").iterdir())
    assert len(snapshots) == 1
    snap = snapshots[0]
    assert outcome.snapshot == str(snap)  # the ledger-recorded path is real
    copied = sqlite3.connect(snap / "claude-mem.db")
    assert copied.execute("SELECT count(*) FROM t").fetchone()[0] == 1
    copied.close()
    assert (snap / "backfill.json").exists()
    assert (snap / "chroma" / "segment").read_text() == "vectors"
    # the nested chroma db is a VALID sqlite copy, not a raw byte copy
    nested = sqlite3.connect(snap / "chroma" / "chroma.sqlite3")
    assert nested.execute("SELECT y FROM v").fetchone()[0] == 7
    assert nested.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    nested.close()
    # sidecars never copied — at any depth
    assert not (snap / "claude-mem.db-wal").exists()
    assert not (snap / "claude-mem.db-shm").exists()
    assert not (snap / "chroma" / "chroma.sqlite3-wal").exists()


def test_backup_plugin_data_prunes_keeping_the_newest_two_snapshots(
    mem_data_dir: Path, tmp_path: Path
) -> None:
    backups = tmp_path / "backups"
    home = backups / "plugin-data" / "claude-mem@thedotmack"
    created: list[str] = []
    for _ in range(3):
        before = {p.name for p in home.iterdir()} if home.exists() else set()
        assert backup_plugin_data("claude-mem@thedotmack", backups_dir=backups).ok
        after = {p.name for p in home.iterdir()}
        created.extend(after - before)

    # the survivors are exactly the two NEWEST snapshots, oldest is gone
    assert {p.name for p in home.iterdir()} == set(sorted(created)[-2:])


def test_backup_plugin_data_is_true_for_plugins_without_data(
    tmp_path: Path,
) -> None:
    outcome = backup_plugin_data("hookify@official", backups_dir=tmp_path)
    assert outcome.ok is True and outcome.snapshot is None
    assert not (tmp_path / "plugin-data").exists()


def test_backup_plugin_data_fails_on_an_unreadable_db(
    mem_data_dir: Path, tmp_path: Path
) -> None:
    # A torn/garbage db must fail the snapshot (and thus skip the update),
    # never produce a backup that cannot be restored.
    (mem_data_dir / "claude-mem.db").write_text("not a database at all")
    backups = tmp_path / "backups"

    assert backup_plugin_data("claude-mem@thedotmack", backups_dir=backups).ok is False
    home = backups / "plugin-data" / "claude-mem@thedotmack"
    assert not home.exists() or list(home.iterdir()) == []  # no torn snapshot kept


async def test_update_is_skipped_when_the_backup_fails(
    store: SelfhealStore,
    selfheal_pool: asyncpg.Pool,
    plugins_dir: Path,
    tmp_path: Path,
    claude_shim: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(packages, "marketplace_drift", lambda clone: 3)
    monkeypatch.setattr(
        packages,
        "backup_plugin_data",
        lambda plugin_id, *, backups_dir: BackupOutcome(ok=False),
    )
    run_id = await store.insert_run(run_type="manual", triggered_by="test")

    summary = await propose_updates(
        selfheal_pool,
        store,
        plugins_dir=plugins_dir,
        run_id=run_id,
        doors="open",
        claude_bin=str(claude_shim),
        backups_dir=tmp_path / "backups",
    )

    assert summary.updated == 0
    assert await selfheal_pool.fetchval("SELECT count(*) FROM package_updates") == 0
    # the drift still becomes a proposal — only the auto-apply is withheld
    assert summary.proposals == 2


async def test_refresh_repair_seed_never_touches_a_retired_row(
    store: SelfhealStore,
) -> None:
    from tooling.selfheal.model import FoundBy, RepairStatus
    from tooling.selfheal.store import RepairSeed

    inserted = await store.insert_repair_seed(
        RepairSeed(
            seed_key="pkg-x@m",
            found_by=FoundBy.CHECKER,
            repair_class="package_stale",
            red_evidence="x@m is 3 commit(s) behind",
            status=RepairStatus.PROPOSAL,
        )
    )
    assert inserted is not None
    from tooling.selfheal.model import CloseLabel

    await store.close_repair(
        inserted, label=CloseLabel.REJECTED, reason="not worth chasing this week"
    )

    refreshed = await store.refresh_repair_seed(
        seed_key="pkg-x@m", red_evidence="x@m is 9 commit(s) behind", meta_patch={}
    )

    assert refreshed is False
    row = await store._pool.fetchrow("SELECT status, red_evidence FROM repairs")
    assert row["status"] == "closed"  # a terminal row stays terminal
    assert row["red_evidence"] == "x@m is 3 commit(s) behind"


async def test_propose_uses_the_installed_sha_against_the_clone_tip(
    store: SelfhealStore,
    selfheal_pool: asyncpg.Pool,
    tmp_path: Path,
    claude_shim: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The fallback reports 0 for every clone, so any proposal here can only
    # come from plugin_drift's installed-sha..HEAD measurement.
    monkeypatch.setattr(packages, "marketplace_drift", lambda clone: 0)
    root = tmp_path / "plugins-real-clone"
    (root / "marketplaces").mkdir(parents=True)
    first, _tip = _seed_git_repo(root / "marketplaces" / "claude-plugins-official")
    (root / "marketplaces" / "context7-marketplace").mkdir()
    shape = json.loads(json.dumps(_LIVE_SHAPE))
    shape["plugins"]["skill-creator@claude-plugins-official"][0]["gitCommitSha"] = first
    (root / "installed_plugins.json").write_text(json.dumps(shape))
    run_id = await store.insert_run(run_type="manual", triggered_by="test")

    summary = await propose_updates(
        selfheal_pool,
        store,
        plugins_dir=root,
        run_id=run_id,
        doors="closed",
        claude_bin=str(claude_shim),
        backups_dir=tmp_path / "backups",
    )

    assert summary.proposals == 1  # skill-creator only; context7 fell back to 0
    row = await selfheal_pool.fetchrow("SELECT red_evidence, meta FROM repairs")
    assert "is 1 commit(s) behind" in row["red_evidence"]
    assert row["meta"]["seed_key"] == "pkg-skill-creator@claude-plugins-official"
    assert row["meta"]["measured_by"] == "installed_sha"


def test_a_marketplace_that_is_not_its_own_checkout_is_named_as_such(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`claude-plugins-official` is not a clone at all — it is a plain
    directory inside the owner's own `~/.claude` repo (no `.git`, a `.gcs-sha`
    beside it). Every run therefore ran `git fetch origin` against the OWNER'S
    repo, got "'origin' does not appear to be a git repository", and filed it
    as a broken clone.

    The two are different facts and only one of them is ours to act on: a
    clone with a dead remote is a repair, a directory that was never a clone
    is a fact about how it was installed. Saying so plainly is the whole fix —
    the machine must not offer to repair the owner's personal repo.
    """
    not_a_clone = tmp_path / "marketplaces" / "installed-by-tarball"
    not_a_clone.mkdir(parents=True)
    calls: list[list[str]] = []

    def _spy(argv: list[str], **_: object) -> object:
        calls.append(argv)
        raise AssertionError("no git command may run against a non-checkout")

    monkeypatch.setattr(packages, "_run", _spy)

    with structlog.testing.capture_logs() as logs:
        assert packages.marketplace_drift(not_a_clone) is None

    assert calls == []
    events = [entry["event"] for entry in logs]
    assert "marketplace_not_a_checkout" in events
    assert "marketplace_fetch_failed" not in events
