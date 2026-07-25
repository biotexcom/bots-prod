from __future__ import annotations

import json
import subprocess
from pathlib import Path

import asyncpg
import pytest
import pytest_asyncio

from tooling.selfheal import packages
from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.packages import (
    cli_version,
    marketplace_drift,
    memory_files,
    propose_updates,
    read_installed_plugins,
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
    )

    assert summary.proposals == 2
    assert summary.updated == 0
    rows = await selfheal_pool.fetch(
        "SELECT repair_class, status FROM repairs ORDER BY id"
    )
    assert {r["repair_class"] for r in rows} == {"package_stale"}
    assert {r["status"] for r in rows} == {"proposal"}
    # doors closed = the updater subprocess never ran
    assert not sentinel.exists()


async def test_propose_updates_is_idempotent(
    store: SelfhealStore,
    selfheal_pool: asyncpg.Pool,
    plugins_dir: Path,
    projects_dir: Path,
    claude_shim: Path,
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
    )

    assert summary.proposals == 0
    assert await selfheal_pool.fetchval("SELECT count(*) FROM repairs") == 0


async def test_propose_updates_tolerates_unknowable_drift(
    store: SelfhealStore,
    selfheal_pool: asyncpg.Pool,
    plugins_dir: Path,
    claude_shim: Path,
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
    )

    assert summary.proposals == 0


async def test_auto_apply_lane_records_a_held_update_when_doors_are_open(
    store: SelfhealStore,
    selfheal_pool: asyncpg.Pool,
    plugins_dir: Path,
    projects_dir: Path,
    claude_shim: Path,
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
    )

    # only the official marketplace is in the auto-apply lane
    assert summary.updated == 1
    row = await selfheal_pool.fetchrow("SELECT * FROM package_updates")
    assert row is not None
    assert row["package"] == "package:skill-creator@claude-plugins-official"
    assert row["outcome"] == "held"
    assert row["run_id"] == run_id


async def test_auto_apply_rolls_back_when_the_smoke_test_fails(
    store: SelfhealStore,
    selfheal_pool: asyncpg.Pool,
    plugins_dir: Path,
    projects_dir: Path,
    claude_shim: Path,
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
    )

    outcome = await selfheal_pool.fetchval("SELECT outcome FROM package_updates")
    assert outcome == "rolled_back"


async def test_a_hung_update_subprocess_degrades_and_never_fails_the_pass(
    store: SelfhealStore,
    selfheal_pool: asyncpg.Pool,
    plugins_dir: Path,
    claude_shim: Path,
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
    )

    assert summary.updated == 0
    assert await selfheal_pool.fetchval("SELECT count(*) FROM package_updates") == 0


async def test_failed_reinstall_falls_back_to_disable_and_records_both(
    store: SelfhealStore,
    selfheal_pool: asyncpg.Pool,
    plugins_dir: Path,
    claude_shim: Path,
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
    )

    row = await selfheal_pool.fetchrow("SELECT * FROM package_updates")
    assert row is not None
    assert row["outcome"] == "rolled_back"
    assert row["meta"]["reinstalled"] is False
    assert row["meta"]["disabled"] is True


async def test_propose_updates_refreshes_drift_in_place(
    store: SelfhealStore,
    selfheal_pool: asyncpg.Pool,
    plugins_dir: Path,
    projects_dir: Path,
    claude_shim: Path,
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
