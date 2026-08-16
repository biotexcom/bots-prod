"""The candidate judge and the `--admit` probe (selfheal-hook-shadow §4.6/C5)."""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import asyncpg
import pytest

from tests.tooling.selfheal.conftest import run_git
from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.engine import shadow as shadow_module
from tooling.selfheal.engine.batteries import BatteryEntry
from tooling.selfheal.engine.conductor import ConductorConfig, _RunContext, _Tally
from tooling.selfheal.engine.shadow import (
    AdmitResult,
    admit_candidate,
    ingest_shadow_events,
    settle_shadow_ladders,
    shadow_lane_for,
)
from tooling.selfheal.engine.shadow_bundle import (
    STANZA_MARKER,
    ShadowStage,
    read_manifest,
    write_manifest,
)
from tooling.selfheal.model import FoundBy, Kind, RepairStatus, World
from tooling.selfheal.store import ArtifactSeed, RepairSeed, SelfhealStore

_HOOK = ".claude/hooks/demo-gate.sh"
_BATTERY = "battery-demo.sh"
_CANDIDATE = f"""#!/bin/bash
{STANZA_MARKER} — do not edit)
exit 0
"""


def _repo(tmp_path: Path, *, bundle: bool = True, shadow: bool = True) -> Path:
    """A repo_root with a manifest, a battery, a live hook and (maybe) a bundle."""
    hooks = tmp_path / ".claude/hooks"
    hooks.mkdir(parents=True)
    (hooks / "demo-gate.sh").write_text("#!/bin/bash\nexit 0\n", encoding="utf-8")
    batteries = tmp_path / "tooling/selfheal/batteries"
    batteries.mkdir(parents=True)
    (batteries / _BATTERY).write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
    (batteries / "manifest.json").write_text(
        json.dumps(
            {
                "version": 1,
                "batteries": {
                    _HOOK: {
                        "battery": _BATTERY,
                        "scenarios": 1,
                        "shadow": shadow,
                    }
                },
                "uncovered": [],
            }
        ),
        encoding="utf-8",
    )
    if bundle:
        candidate_dir = hooks / "shadows/demo-gate"
        candidate_dir.mkdir(parents=True)
        (candidate_dir / "demo-gate.sh").write_text(_CANDIDATE, encoding="utf-8")
        (candidate_dir / "shadow.json").write_text(
            json.dumps(
                {"stage": "shadow", "repair_id": 457, "expected_divergences": []}
            ),
            encoding="utf-8",
        )
    return tmp_path


#: Every file `_repo` plants — enumerated rather than walked, because a raw
#: tree walk in tests is banned (tests/test_tree_walk_helper_drift.py).
_PLANTED = (
    ".claude/hooks/demo-gate.sh",
    ".claude/hooks/shadows/demo-gate/demo-gate.sh",
    ".claude/hooks/shadows/demo-gate/shadow.json",
    "tooling/selfheal/batteries/battery-demo.sh",
    "tooling/selfheal/batteries/manifest.json",
)


def _snapshot(repo: Path) -> dict[str, bytes]:
    return {
        name: (repo / name).read_bytes() for name in _PLANTED if (repo / name).is_file()
    }


def test_an_admit_result_reason_must_match_ok() -> None:
    """ok <=> no reason — the refusal sentence is quoted into the fixer's
    prompt and the row verbatim, so the two fields may never disagree."""
    with pytest.raises(ValueError, match="reason"):
        AdmitResult(ok=True, reason="but the battery was red")
    with pytest.raises(ValueError, match="reason"):
        AdmitResult(ok=False, reason="")


def test_shadow_lane_for_reads_the_manifest_flag() -> None:
    """The flag is the ONE predicate (C2), and an unknown path is fail-closed:
    a hook nobody declared keeps today's direct-edit flow."""
    manifest = {
        "a.sh": BatteryEntry(
            hook_path="a.sh", battery="b.sh", scenarios=1, shadow=True
        ),
        "b.sh": BatteryEntry(hook_path="b.sh", battery="b.sh", scenarios=1),
    }

    assert shadow_lane_for(manifest, "a.sh") is True
    assert shadow_lane_for(manifest, "b.sh") is False
    assert shadow_lane_for(manifest, "nowhere.sh") is False
    assert shadow_lane_for(manifest, None) is False


def test_admit_refuses_a_hook_the_manifest_does_not_flag(tmp_path: Path) -> None:
    """C2 in mechanical form: the ladder installs nothing for a hook whose
    manifest row says `shadow: false` — those keep the direct-edit flow."""
    repo = _repo(tmp_path, shadow=False)

    result = admit_candidate(repo_root=repo, hook_path=_HOOK)

    assert result.ok is False
    assert "shadow lane" in result.reason


def test_admit_is_red_without_a_bundle(tmp_path: Path) -> None:
    """THE probe's pre-fix RED (C5): the exact command the three pilots carry,
    against a tree where no fixer has run yet."""
    repo = _repo(tmp_path, bundle=False)

    result = admit_candidate(repo_root=repo, hook_path=_HOOK)

    assert result.ok is False
    assert "no candidate bundle" in result.reason


def test_admit_is_red_when_the_bundle_is_invalid(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Whatever validate_bundle says rides into the reason verbatim — that
    sentence reaches the fixer's next prompt."""
    repo = _repo(tmp_path)
    monkeypatch.setattr(
        shadow_module, "validate_bundle", lambda **_: ("the sky is the wrong colour",)
    )

    result = admit_candidate(repo_root=repo, hook_path=_HOOK)

    assert result.ok is False
    assert "the sky is the wrong colour" in result.reason


def test_admit_runs_the_battery_against_the_overlay_not_the_live_hooks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The battery must judge the candidate AS IF INSTALLED — against a temp
    overlay, never against the live tree it would otherwise have to mutate."""
    repo = _repo(tmp_path)
    seen: dict[str, object] = {}

    def _judge(
        *, repo_root: Path, entry: BatteryEntry, worktree: Path
    ) -> tuple[str, str]:
        # Read INSIDE the callback: the overlay is a TemporaryDirectory and is
        # gone by the time admit_candidate returns — which is the point.
        seen["worktree"] = worktree
        seen["live"] = (worktree / ".claude/hooks/demo-gate.sh").read_text(
            encoding="utf-8"
        )
        return "green", "ALL PASS"

    monkeypatch.setattr(shadow_module, "judge_hook_change", _judge)

    result = admit_candidate(repo_root=repo, hook_path=_HOOK)

    assert result.ok is True
    assert seen["worktree"] != repo
    # the candidate's bytes sit at the LIVE name inside the overlay...
    assert seen["live"] == _CANDIDATE
    # ...and the real tree still holds the old hook.
    assert (repo / _HOOK).read_text(encoding="utf-8") == "#!/bin/bash\nexit 0\n"


def test_admit_is_red_on_a_battery_red_and_carries_the_output_tail(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _repo(tmp_path)
    monkeypatch.setattr(
        shadow_module,
        "judge_hook_change",
        lambda **_: ("battery_red", "FAIL  7 the gate stopped gating"),
    )

    result = admit_candidate(repo_root=repo, hook_path=_HOOK)

    assert result.ok is False
    assert result.battery_verdict == "battery_red"
    assert "the gate stopped gating" in result.battery_output


def test_admit_is_green_on_a_valid_bundle_and_a_green_battery(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Non-vacuity: the happy path is reachable and says nothing else."""
    repo = _repo(tmp_path)
    monkeypatch.setattr(
        shadow_module, "judge_hook_change", lambda **_: ("green", "ALL PASS")
    )

    result = admit_candidate(repo_root=repo, hook_path=_HOOK)

    assert (result.ok, result.reason) == (True, "")
    assert result.battery_verdict == "green"


def test_admit_leaves_the_repo_root_untouched(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A judge that wrote into the tree it judges would be no judge at all."""
    repo = _repo(tmp_path)
    monkeypatch.setattr(
        shadow_module, "judge_hook_change", lambda **_: ("green", "ALL PASS")
    )
    before = _snapshot(repo)

    admit_candidate(repo_root=repo, hook_path=_HOOK)

    assert _snapshot(repo) == before


# --- the Saturday leg (T9) ---------------------------------------------------


def _ladder_repo(git_sandbox: Path, *, stage: str = "shadow") -> Path:
    """The sandbox with one live hook, one battery and one INSTALLED bundle."""
    repo = _repo(git_sandbox, shadow=True)
    manifest_path = repo / ".claude/hooks/shadows/demo-gate/shadow.json"
    manifest_path.write_text(
        json.dumps(
            {
                "stage": stage,
                "repair_id": 1,
                "expected_divergences": [],
                "old_sha": _sha256(repo / _HOOK),
                "installed_at": "2026-08-01T03:00:00+00:00",
                "stage_since": "2026-08-01T03:00:00+00:00",
            }
        ),
        encoding="utf-8",
    )
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-qm", "install the candidate")
    return repo


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _events(repo: Path, count: int, verdict: str = "agree") -> None:
    run_dir = repo / ".git/hook-shadow"
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "events.jsonl").write_text(
        "".join(f"{_event_line(verdict)}\n" for _ in range(count)), encoding="utf-8"
    )


def _event_line(verdict: str) -> str:
    return json.dumps(
        {
            "ts": "2026-08-20T03:00:00Z",
            "hook": "demo-gate",
            "stage": "shadow",
            "old_exit": 0,
            "cand_exit": 0,
            "verdict": verdict,
            "tag": "",
            "cand_ms": 40,
            "input_sha": "a1b2c3d4e5f6",
            "tool": "Bash",
            "sid": "s-1",
        }
    )


async def _context(repo: Path, store: SelfhealStore, pool: asyncpg.Pool) -> _RunContext:
    run_id = await store.insert_run(run_type="manual", triggered_by="test")
    return _RunContext(
        config=ConductorConfig(run_type="manual", triggered_by="test", repo_root=repo),
        store=store,
        pool=pool,
        run_id=run_id,
        tally=_Tally(),
        decoy_ids=frozenset(),
    )


async def _seed_shadow_repair(store: SelfhealStore) -> int:
    await store.upsert_artifact(
        ArtifactSeed(path=_HOOK, world=World.DEV, kind=Kind.HOOK)
    )
    repair_id = await store.insert_repair_seed(
        RepairSeed(
            seed_key="ladder-1",
            found_by=FoundBy.CHECKER,
            repair_class="hook_defect",
            red_evidence="the gate false-blocks a heredoc payload",
            status=RepairStatus.SHADOWING,
            artifact_path=_HOOK,
            probe="cmd: true",
            action="fix it",
        )
    )
    assert repair_id is not None
    return repair_id


def _install_flag(repo: Path, repair_id: int) -> None:
    """What the dispatcher writes on an undeclared disagreement."""
    run_dir = repo / ".git/hook-shadow"
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "demo-gate.disabled").write_text("", encoding="utf-8")
    (run_dir / "disagree-20260812T000000Z-demo-gate.json").write_text(
        json.dumps({"old_exit": 0, "cand_exit": 2}), encoding="utf-8"
    )


async def test_a_disable_flag_removes_the_bundle_and_parks_the_row(
    git_sandbox: Path, selfheal_pool: asyncpg.Pool
) -> None:
    """The kill already took effect at write time, park-wide. Saturday only
    does the housekeeping: the bundle leaves the tree AND git, the row parks,
    and clearing reported_at puts the kill in the owner's next report."""
    repo = _ladder_repo(git_sandbox)
    store = SelfhealStore(selfheal_pool)
    await run_selfheal_migrations(selfheal_pool)
    repair_id = await _seed_shadow_repair(store)
    _install_flag(repo, repair_id)
    context = await _context(repo, store, selfheal_pool)

    summary = await settle_shadow_ladders(context)

    assert summary.disabled == 1
    assert not (repo / ".claude/hooks/shadows/demo-gate").exists()
    assert "shadows/demo-gate" not in run_git(repo, "ls-files")
    row = await selfheal_pool.fetchrow(
        "SELECT status, meta FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None
    assert row["status"] == "waiting"
    assert row["meta"]["shadow"]["killed_at"]
    assert "reported_at" not in row["meta"]


async def test_a_disable_with_a_failed_commit_still_parks_the_row(
    git_sandbox: Path, selfheal_pool: asyncpg.Pool, monkeypatch: pytest.MonkeyPatch
) -> None:
    """C9: the FLAG is the safety property and it already fired; the commit is
    housekeeping. A failed commit is logged, never a reason to leave a killed
    candidate on the books as live."""
    repo = _ladder_repo(git_sandbox)
    store = SelfhealStore(selfheal_pool)
    await run_selfheal_migrations(selfheal_pool)
    repair_id = await _seed_shadow_repair(store)
    _install_flag(repo, repair_id)
    monkeypatch.setattr(shadow_module, "commit_paths", lambda *a, **k: None)
    context = await _context(repo, store, selfheal_pool)

    summary = await settle_shadow_ladders(context)

    assert summary.disabled == 1
    status = await selfheal_pool.fetchval(
        "SELECT status FROM repairs WHERE id = $1", repair_id
    )
    assert status == "waiting"


async def test_a_clean_shadow_rung_promotes_to_warn_and_nothing_else(
    git_sandbox: Path, selfheal_pool: asyncpg.Pool
) -> None:
    """Promotion moves the STAGE, never a byte of the live hook."""
    repo = _ladder_repo(git_sandbox)
    store = SelfhealStore(selfheal_pool)
    await run_selfheal_migrations(selfheal_pool)
    await _seed_shadow_repair(store)
    _events(repo, 60)
    live_before = (repo / _HOOK).read_bytes()
    context = await _context(repo, store, selfheal_pool)

    summary = await settle_shadow_ladders(context)

    assert (summary.promoted, summary.enforced) == (1, 0)
    manifest = read_manifest(repo / ".claude/hooks/shadows/demo-gate")
    assert manifest.stage is ShadowStage.WARN
    assert manifest.stage_since != manifest.installed_at
    assert (repo / _HOOK).read_bytes() == live_before


async def test_an_unclean_rung_changes_nothing(
    git_sandbox: Path, selfheal_pool: asyncpg.Pool
) -> None:
    repo = _ladder_repo(git_sandbox)
    store = SelfhealStore(selfheal_pool)
    await run_selfheal_migrations(selfheal_pool)
    await _seed_shadow_repair(store)
    _events(repo, 3)
    context = await _context(repo, store, selfheal_pool)

    summary = await settle_shadow_ladders(context)

    assert summary.transitions == 0
    assert read_manifest(repo / ".claude/hooks/shadows/demo-gate").stage is (
        ShadowStage.SHADOW
    )


async def test_the_enforce_swap_refuses_when_the_live_hook_moved(
    git_sandbox: Path, selfheal_pool: asyncpg.Pool
) -> None:
    """Grill 6: master moved under a two-week-old candidate, so installing it
    would silently revert the interim change. Park, never guess."""
    repo = _ladder_repo(git_sandbox, stage="warn")
    store = SelfhealStore(selfheal_pool)
    await run_selfheal_migrations(selfheal_pool)
    repair_id = await _seed_shadow_repair(store)
    _events(repo, 60)
    (repo / _HOOK).write_text("#!/bin/bash\n# someone else fixed it\n", "utf-8")
    run_git(repo, "commit", "-qam", "an interim change to the live hook")
    moved = (repo / _HOOK).read_bytes()
    context = await _context(repo, store, selfheal_pool)

    summary = await settle_shadow_ladders(context)

    assert (summary.enforced, summary.parked) == (0, 1)
    assert (repo / _HOOK).read_bytes() == moved
    meta = await selfheal_pool.fetchval(
        "SELECT meta FROM repairs WHERE id = $1", repair_id
    )
    assert meta["shadow"]["park_reason"] == "superseded"


async def test_the_enforce_swap_installs_the_candidate_and_deletes_the_bundle(
    git_sandbox: Path, selfheal_pool: asyncpg.Pool, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The end of the ladder: the candidate BECOMES the hook, the bundle goes,
    and the row is finally `fixed` with the ladder's own evidence on it."""
    repo = _ladder_repo(git_sandbox, stage="warn")
    store = SelfhealStore(selfheal_pool)
    await run_selfheal_migrations(selfheal_pool)
    repair_id = await _seed_shadow_repair(store)
    _events(repo, 60)
    monkeypatch.setattr(shadow_module, "judge_hook_change", lambda **_: ("green", ""))
    context = await _context(repo, store, selfheal_pool)

    summary = await settle_shadow_ladders(context)

    assert summary.enforced == 1
    assert (repo / _HOOK).read_text(encoding="utf-8") == _CANDIDATE
    assert not (repo / ".claude/hooks/shadows/demo-gate").exists()
    row = await selfheal_pool.fetchrow(
        "SELECT status, green_tier, result_summary FROM repairs WHERE id = $1",
        repair_id,
    )
    assert row is not None
    assert (row["status"], row["green_tier"]) == ("fixed", "fact")
    assert "60 firings" in row["result_summary"]


async def test_a_red_battery_after_the_swap_reverts_it(
    git_sandbox: Path, selfheal_pool: asyncpg.Pool, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The post-swap battery is the last gate before the candidate decides for
    real; red means the tree goes back to the old hook and the row parks."""
    repo = _ladder_repo(git_sandbox, stage="warn")
    store = SelfhealStore(selfheal_pool)
    await run_selfheal_migrations(selfheal_pool)
    repair_id = await _seed_shadow_repair(store)
    _events(repo, 60)
    old_bytes = (repo / _HOOK).read_bytes()
    monkeypatch.setattr(
        shadow_module, "judge_hook_change", lambda **_: ("battery_red", "FAIL 3")
    )
    context = await _context(repo, store, selfheal_pool)

    summary = await settle_shadow_ladders(context)

    assert (summary.enforced, summary.parked) == (0, 1)
    assert (repo / _HOOK).read_bytes() == old_bytes
    row = await selfheal_pool.fetchrow(
        "SELECT status, meta FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None
    assert row["status"] == "waiting"
    assert row["meta"]["shadow"]["park_reason"] == "battery_red"


async def test_a_refused_swap_commit_restores_the_swap_and_keeps_the_rung(
    git_sandbox: Path, selfheal_pool: asyncpg.Pool, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`fixed` must carry its commit (the evidence law). When git refuses the
    swap commit — an ENVIRONMENT fault, not the candidate's — the byte-swap is
    undone, the bundle comes back from git, and the rung retries next
    Saturday instead of parking or claiming a fix (Post-work review)."""
    repo = _ladder_repo(git_sandbox, stage="warn")
    store = SelfhealStore(selfheal_pool)
    await run_selfheal_migrations(selfheal_pool)
    repair_id = await _seed_shadow_repair(store)
    _events(repo, 60)
    old_bytes = (repo / _HOOK).read_bytes()
    monkeypatch.setattr(shadow_module, "judge_hook_change", lambda **_: ("green", ""))
    monkeypatch.setattr(shadow_module, "commit_paths", lambda *_args: None)
    context = await _context(repo, store, selfheal_pool)

    summary = await settle_shadow_ladders(context)

    assert (summary.enforced, summary.parked) == (0, 0)
    assert (repo / _HOOK).read_bytes() == old_bytes
    assert (repo / ".claude/hooks/shadows/demo-gate/shadow.json").is_file()
    row = await selfheal_pool.fetchrow(
        "SELECT status, meta FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None
    assert row["status"] == "shadowing"


async def test_a_red_battery_revert_restamps_the_config_manifest(
    git_sandbox: Path, selfheal_pool: asyncpg.Pool, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The revert is a hook-content change like any other: without a re-stamp
    the approved-config sha stays at the SWAPPED tree and the config watchman
    false-fires on every later session."""
    repo = _ladder_repo(git_sandbox, stage="warn")
    store = SelfhealStore(selfheal_pool)
    await run_selfheal_migrations(selfheal_pool)
    await _seed_shadow_repair(store)
    _events(repo, 60)
    restamped: list[int] = []
    owned: list[tuple[str, ...]] = []

    def _spy(_root: object, repair_id: int, owned_paths: object = ()) -> None:
        restamped.append(repair_id)
        owned.append(tuple(owned_paths))  # type: ignore[arg-type]

    monkeypatch.setattr(shadow_module, "restamp_config_manifest", _spy)
    monkeypatch.setattr(
        shadow_module, "judge_hook_change", lambda **_: ("battery_red", "FAIL 3")
    )
    context = await _context(repo, store, selfheal_pool)

    await settle_shadow_ladders(context)

    # the LAST stamp lands after the revert, over the restored bytes
    assert restamped and restamped[-1] == 1
    # ...and it states WHICH governed paths it may bless: this hook and its
    # bundle, never the whole tree (the scoped-re-stamp rule).
    assert owned[-1] and all(".claude/hooks" in root for root in owned[-1])


async def test_the_log_is_never_rotated_while_a_ladder_is_live(
    git_sandbox: Path, selfheal_pool: asyncpg.Pool, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Settle re-tallies each rung's WHOLE window from this file every
    Saturday; rotating it mid-ladder would wipe the window's evidence right
    before the rung is judged."""
    repo = _ladder_repo(git_sandbox)
    store = SelfhealStore(selfheal_pool)
    await run_selfheal_migrations(selfheal_pool)
    await _seed_shadow_repair(store)
    _events(repo, 5)
    monkeypatch.setattr(shadow_module, "_ROTATE_AT_BYTES", 1)
    context = await _context(repo, store, selfheal_pool)

    assert await ingest_shadow_events(context) == 5

    log = repo / ".git/hook-shadow/events.jsonl"
    assert log.is_file()
    assert not log.with_suffix(".jsonl.1").exists()


async def test_the_fully_ingested_log_rotates_once_no_ladder_is_live(
    git_sandbox: Path, selfheal_pool: asyncpg.Pool, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The growth bound still holds: with every ladder settled, the ingested
    log moves to its ONE kept generation."""
    repo = _repo(git_sandbox, bundle=False)
    store = SelfhealStore(selfheal_pool)
    await run_selfheal_migrations(selfheal_pool)
    _events(repo, 5)
    monkeypatch.setattr(shadow_module, "_ROTATE_AT_BYTES", 1)
    context = await _context(repo, store, selfheal_pool)

    await ingest_shadow_events(context)

    log = repo / ".git/hook-shadow/events.jsonl"
    assert not log.is_file()
    assert log.with_suffix(".jsonl.1").is_file()


async def test_an_aged_out_shadow_parks_with_insufficient_traffic(
    git_sandbox: Path, selfheal_pool: asyncpg.Pool
) -> None:
    """Grill 8: a near-zero-traffic hook must not ride forever — it parks with
    an honest reason instead of sitting `shadowing` out of anyone's sight."""
    repo = _ladder_repo(git_sandbox)
    bundle = repo / ".claude/hooks/shadows/demo-gate"
    manifest = read_manifest(bundle)
    write_manifest(
        bundle,
        replace(
            manifest,
            installed_at=datetime(2026, 1, 1, tzinfo=UTC),
            stage_since=datetime(2026, 1, 1, tzinfo=UTC),
        ),
    )
    store = SelfhealStore(selfheal_pool)
    await run_selfheal_migrations(selfheal_pool)
    repair_id = await _seed_shadow_repair(store)
    _events(repo, 2)
    context = await _context(repo, store, selfheal_pool)

    summary = await settle_shadow_ladders(context)

    assert summary.parked == 1
    assert not bundle.exists()
    meta = await selfheal_pool.fetchval(
        "SELECT meta FROM repairs WHERE id = $1", repair_id
    )
    assert meta["shadow"]["park_reason"] == "insufficient_traffic"


async def test_ingest_records_four_metrics_per_hook_and_rotates_by_offset(
    git_sandbox: Path, selfheal_pool: asyncpg.Pool
) -> None:
    """Rotation is by BYTE OFFSET, never by truncation: a session appending
    while the run reads must not lose its event."""
    repo = _ladder_repo(git_sandbox)
    store = SelfhealStore(selfheal_pool)
    await run_selfheal_migrations(selfheal_pool)
    await _seed_shadow_repair(store)
    _events(repo, 5)
    context = await _context(repo, store, selfheal_pool)

    first = await ingest_shadow_events(context)

    names = await selfheal_pool.fetch(
        "SELECT name, value FROM metrics WHERE name LIKE 'shadow_%' ORDER BY name"
    )
    assert [row["name"] for row in names] == [
        "shadow_agreements",
        "shadow_errors",
        "shadow_firings",
        "shadow_intended",
    ]
    assert first == 5

    # a concurrent session appends AFTER the read point
    log = repo / ".git/hook-shadow/events.jsonl"
    with log.open("a", encoding="utf-8") as handle:
        handle.write(f"{_event_line('agree')}\n")

    assert await ingest_shadow_events(context) == 1


async def test_ingest_starts_over_when_the_log_shrank(
    git_sandbox: Path, selfheal_pool: asyncpg.Pool
) -> None:
    """`state.shadow_log_offset` can outlive a rotation that happened while no
    ladder was live; seeking past EOF would silently drop every event in the
    fresh file until it happened to outgrow the stale offset."""
    repo = _ladder_repo(git_sandbox)
    store = SelfhealStore(selfheal_pool)
    await run_selfheal_migrations(selfheal_pool)
    await _seed_shadow_repair(store)
    _events(repo, 5)
    context = await _context(repo, store, selfheal_pool)
    assert await ingest_shadow_events(context) == 5

    _events(repo, 2)  # a FRESH, shorter file — as after a rotation elsewhere

    assert await ingest_shadow_events(context) == 2


async def test_a_stamp_merges_into_existing_shadow_meta(
    git_sandbox: Path, selfheal_pool: asyncpg.Pool
) -> None:
    """Each ladder transition LAYERS keys onto `meta.shadow`; an overwrite
    would erase the install clock the enforce report reads weeks later."""
    repo = _ladder_repo(git_sandbox)
    store = SelfhealStore(selfheal_pool)
    await run_selfheal_migrations(selfheal_pool)
    repair_id = await _seed_shadow_repair(store)
    await store.merge_repair_meta(
        repair_id, {"shadow": {"stage": "shadow", "installed_at": "2026-08-01"}}
    )
    context = await _context(repo, store, selfheal_pool)

    await shadow_module._stamp_shadow_meta(
        context, repair_id, {"park_reason": "disagreement"}
    )

    meta = await selfheal_pool.fetchval(
        "SELECT meta FROM repairs WHERE id = $1", repair_id
    )
    assert meta["shadow"]["park_reason"] == "disagreement"
    assert meta["shadow"]["stage"] == "shadow"
    assert meta["shadow"]["installed_at"] == "2026-08-01"


async def test_quarantine_files_older_than_the_cap_are_pruned(
    git_sandbox: Path, selfheal_pool: asyncpg.Pool
) -> None:
    """Grill 10: a disagreement dump holds the RAW input, so it must not live
    forever — it is pruned at the same age cap the ladder itself uses."""
    repo = _ladder_repo(git_sandbox)
    store = SelfhealStore(selfheal_pool)
    await run_selfheal_migrations(selfheal_pool)
    await _seed_shadow_repair(store)
    run_dir = repo / ".git/hook-shadow"
    run_dir.mkdir(parents=True, exist_ok=True)
    stale = run_dir / "disagree-20260101T000000Z-demo-gate.json"
    fresh = run_dir / "disagree-20260812T000000Z-demo-gate.json"
    for path in (stale, fresh):
        path.write_text("{}", encoding="utf-8")
    os.utime(stale, (0, 0))
    context = await _context(repo, store, selfheal_pool)

    await settle_shadow_ladders(context)

    assert not stale.exists()
    assert fresh.exists()
