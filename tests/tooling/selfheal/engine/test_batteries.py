"""The battery contract: manifest, runner, green/red/error, HOOKS_DIR."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tooling.selfheal.engine.batteries import (
    BatteryEntry,
    battery_for_hook,
    judge_hook_change,
    load_manifest,
    run_battery,
    sweep_all_batteries,
)
from tooling.selfheal.store import RepairSeed

_REPO_ROOT = Path(__file__).resolve().parents[4]


def _stub_repo(tmp_path: Path, script: str, *, name: str = "b.sh") -> Path:
    """A minimal repo_root holding ONE battery file."""
    batteries = tmp_path / "tooling/selfheal/batteries"
    batteries.mkdir(parents=True, exist_ok=True)
    (batteries / name).write_text(script, encoding="utf-8")
    return tmp_path


def _entry(name: str = "b.sh") -> BatteryEntry:
    return BatteryEntry(hook_path=".claude/hooks/x.sh", battery=name, scenarios=1)


def test_load_manifest_reads_every_entry() -> None:
    """The shipped manifest parses, and every entry names a real battery."""
    manifest = load_manifest(_REPO_ROOT)

    assert manifest, "the manifest is empty"
    for path, entry in manifest.items():
        assert entry.hook_path == path
        assert entry.scenarios > 0, f"{path} claims no scenarios"
        assert (_REPO_ROOT / "tooling/selfheal/batteries" / entry.battery).is_file(), (
            f"{path} names a battery that does not exist: {entry.battery}"
        )


def test_battery_for_hook_returns_none_for_an_unlisted_path() -> None:
    manifest = load_manifest(_REPO_ROOT)
    assert battery_for_hook(manifest, ".claude/hooks/nope.sh") is None
    assert battery_for_hook(manifest, None) is None


def test_run_battery_green_on_exit_zero(tmp_path: Path) -> None:
    repo = _stub_repo(tmp_path, "#!/usr/bin/env bash\necho ok\nexit 0\n")

    result = run_battery(repo_root=repo, entry=_entry(), hooks_dir=tmp_path)

    assert result.status == "green"
    assert result.exit_code == 0
    assert "ok" in result.output


def test_run_battery_marks_its_traffic_synthetic(tmp_path: Path) -> None:
    """Grill finding 2: a battery executes INSTALLED hooks with fake stdin, so
    without this flag every battery run, the weekly sweep and settle_landed_hook
    would write synthetic agreements into the real-traffic log and inflate the
    promotion streak — the exact battery-is-not-live-fire confusion this phase
    cures."""
    repo = _stub_repo(
        tmp_path,
        '#!/usr/bin/env bash\nprintf "%s" "${HOOK_SHADOW_SKIP:-unset}"\n',
    )

    result = run_battery(repo_root=repo, entry=_entry(), hooks_dir=tmp_path)

    assert result.output.strip() == "1"


def test_run_battery_red_on_exit_one(tmp_path: Path) -> None:
    repo = _stub_repo(tmp_path, "#!/usr/bin/env bash\necho nope\nexit 1\n")

    result = run_battery(repo_root=repo, entry=_entry(), hooks_dir=tmp_path)

    assert result.status == "red"
    assert result.exit_code == 1


@pytest.mark.parametrize("code", [2, 127])
def test_run_battery_error_on_any_other_exit(tmp_path: Path, code: int) -> None:
    """ "Couldn't check" is never a pass AND never a culprit (fail-closed)."""
    repo = _stub_repo(tmp_path, f"#!/usr/bin/env bash\nexit {code}\n")

    result = run_battery(repo_root=repo, entry=_entry(), hooks_dir=tmp_path)

    assert result.status == "error"
    assert result.exit_code == code


def test_run_battery_error_on_a_missing_file(tmp_path: Path) -> None:
    repo = _stub_repo(tmp_path, "#!/usr/bin/env bash\nexit 0\n")

    result = run_battery(
        repo_root=repo, entry=_entry("does-not-exist.sh"), hooks_dir=tmp_path
    )

    assert result.status == "error"
    assert result.exit_code is None


def test_run_battery_error_on_timeout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import tooling.selfheal.engine.batteries as batteries_mod

    monkeypatch.setattr(batteries_mod, "BATTERY_TIMEOUT_S", 1)
    repo = _stub_repo(tmp_path, "#!/usr/bin/env bash\nsleep 30\n")

    result = run_battery(repo_root=repo, entry=_entry(), hooks_dir=tmp_path)

    assert result.status == "error"
    assert result.exit_code is None
    assert "timed out" in result.output


def test_run_battery_passes_hooks_dir_through(tmp_path: Path) -> None:
    """The judge runs MASTER's battery file against the hooks UNDER TEST."""
    repo = _stub_repo(tmp_path, '#!/usr/bin/env bash\necho "HD=$HOOKS_DIR"\n')
    hooks = tmp_path / "elsewhere/.claude/hooks"
    hooks.mkdir(parents=True)

    result = run_battery(repo_root=repo, entry=_entry(), hooks_dir=hooks)

    assert f"HD={hooks}" in result.output


def test_manifest_json_is_shaped_as_the_loader_expects() -> None:
    raw = json.loads(
        (_REPO_ROOT / "tooling/selfheal/batteries/manifest.json").read_text(
            encoding="utf-8"
        )
    )
    assert raw["version"] == 1
    assert isinstance(raw["uncovered"], list)
    assert set(raw) == {"version", "batteries", "uncovered"}


def _counter_battery(tmp_path: Path, codes: str) -> Path:
    """A battery whose exit code walks `codes` (one digit per invocation).

    Lets a scenario express "red then green" or "red twice" — the difference
    between a flake and a culprit.
    """
    repo = tmp_path / "repo"
    batteries = repo / "tooling/selfheal/batteries"
    batteries.mkdir(parents=True, exist_ok=True)
    counter = tmp_path / "counter"
    counter.write_text("0", encoding="utf-8")
    (batteries / "b.sh").write_text(
        "#!/usr/bin/env bash\n"
        f'CODES="{codes}"\n'
        f'N=$(cat "{counter}")\n'
        f'echo $((N + 1)) > "{counter}"\n'
        'echo "HOOKS_DIR=$HOOKS_DIR"\n'
        'exit "${CODES:$N:1}"\n',
        encoding="utf-8",
    )
    return repo


def test_judge_returns_green_when_the_worktree_battery_passes(
    tmp_path: Path,
) -> None:
    repo = _counter_battery(tmp_path, "0")

    verdict, _ = judge_hook_change(
        repo_root=repo, entry=_entry(), worktree=tmp_path / "wt"
    )

    assert verdict == "green"


def test_master_red_reports_infra_not_culprit(tmp_path: Path) -> None:
    """Worktree red AND master red => pre-existing corruption, not this fix."""
    repo = _counter_battery(tmp_path, "11")

    verdict, _ = judge_hook_change(
        repo_root=repo, entry=_entry(), worktree=tmp_path / "wt"
    )

    assert verdict == "battery_infra_red"


def test_a_flake_is_filtered_by_the_retry(tmp_path: Path) -> None:
    """worktree red -> master green -> worktree retry GREEN => not a culprit."""
    repo = _counter_battery(tmp_path, "100")

    verdict, _ = judge_hook_change(
        repo_root=repo, entry=_entry(), worktree=tmp_path / "wt"
    )

    assert verdict == "green"


def test_persistent_worktree_red_blames_the_fix(tmp_path: Path) -> None:
    """worktree red -> master green -> worktree retry RED => the fix is it."""
    repo = _counter_battery(tmp_path, "101")

    verdict, _ = judge_hook_change(
        repo_root=repo, entry=_entry(), worktree=tmp_path / "wt"
    )

    assert verdict == "battery_red"


def test_error_never_reads_as_pass_or_culprit(tmp_path: Path) -> None:
    """A runner failure retries once, then is its OWN verdict."""
    repo = _counter_battery(tmp_path, "22")

    verdict, _ = judge_hook_change(
        repo_root=repo, entry=_entry(), worktree=tmp_path / "wt"
    )

    assert verdict == "battery_error"


def test_a_transient_error_that_clears_on_retry_is_judged_normally(
    tmp_path: Path,
) -> None:
    repo = _counter_battery(tmp_path, "20")

    verdict, _ = judge_hook_change(
        repo_root=repo, entry=_entry(), worktree=tmp_path / "wt"
    )

    assert verdict == "green"


def _manifest_repo(tmp_path: Path, entries: dict[str, tuple[str, int]]) -> Path:
    repo = tmp_path / "repo"
    (repo / "tooling/selfheal/batteries").mkdir(parents=True, exist_ok=True)
    (repo / "tooling/selfheal/batteries/manifest.json").write_text(
        json.dumps(
            {
                "version": 1,
                "batteries": {
                    hook: {"battery": b, "scenarios": n}
                    for hook, (b, n) in entries.items()
                },
                "uncovered": [],
            }
        ),
        encoding="utf-8",
    )
    return repo


async def test_sweep_runs_each_battery_file_once(tmp_path: Path) -> None:
    """battery-c covers eight hooks — it must not run seven times."""
    repo = _manifest_repo(
        tmp_path,
        {
            ".claude/hooks/a.sh": ("shared.sh", 1),
            ".claude/hooks/b.sh": ("shared.sh", 1),
            ".claude/hooks/c.sh": ("shared.sh", 1),
        },
    )
    counter = tmp_path / "runs"
    counter.write_text("0", encoding="utf-8")
    (repo / "tooling/selfheal/batteries/shared.sh").write_text(
        f'#!/usr/bin/env bash\nN=$(cat "{counter}")\necho $((N + 1)) > "{counter}"\n'
        "exit 0\n",
        encoding="utf-8",
    )

    ran, opened = await sweep_all_batteries(_NullStore(), repo_root=repo, run_id=1)

    assert (ran, opened) == (1, 0)
    assert counter.read_text(encoding="utf-8").strip() == "1"


async def test_sweep_opens_a_finding_for_a_red_battery(tmp_path: Path) -> None:
    """Silent hook corruption (design E11) becomes queued work within 7 days."""
    repo = _manifest_repo(tmp_path, {".claude/hooks/x.sh": ("red.sh", 2)})
    (repo / "tooling/selfheal/batteries/red.sh").write_text(
        "#!/usr/bin/env bash\necho broken\nexit 1\n", encoding="utf-8"
    )
    store = _NullStore()

    ran, opened = await sweep_all_batteries(store, repo_root=repo, run_id=7)

    assert (ran, opened) == (1, 1)
    (seed,) = store.seeds
    assert seed.status.value == "open"
    assert seed.artifact_path == ".claude/hooks/x.sh"
    assert seed.action and seed.probe and seed.probe.startswith("cmd: ")


async def test_sweep_is_silent_when_everything_is_green(tmp_path: Path) -> None:
    repo = _manifest_repo(tmp_path, {".claude/hooks/x.sh": ("ok.sh", 1)})
    (repo / "tooling/selfheal/batteries/ok.sh").write_text(
        "#!/usr/bin/env bash\nexit 0\n", encoding="utf-8"
    )
    store = _NullStore()

    assert await sweep_all_batteries(store, repo_root=repo, run_id=1) == (1, 0)
    assert store.seeds == []


class _NullStore:
    """Captures the seeds the sweep would write, without a database."""

    def __init__(self) -> None:
        self.seeds: list[RepairSeed] = []

    async def insert_repair_seed(self, seed: RepairSeed) -> int:
        self.seeds.append(seed)
        return len(self.seeds)

    async def has_live_sweep_finding(self, battery: str) -> bool:
        return any(s.meta.get("battery") == battery for s in self.seeds)


async def test_sweep_dedupes_a_still_red_battery(tmp_path: Path) -> None:
    """A battery red for weeks accumulates on ONE row, never one per Saturday
    (the friction-counter precedent) — and a fixed-then-red-again battery can
    open a FRESH row, which a stable seed key would block forever."""
    repo = _manifest_repo(tmp_path, {".claude/hooks/x.sh": ("red.sh", 2)})
    (repo / "tooling/selfheal/batteries/red.sh").write_text(
        "#!/usr/bin/env bash\nexit 1\n", encoding="utf-8"
    )
    store = _NullStore()

    first = await sweep_all_batteries(store, repo_root=repo, run_id=7)
    second = await sweep_all_batteries(store, repo_root=repo, run_id=8)

    assert first == (1, 1)
    assert second == (1, 0)
    assert len(store.seeds) == 1


async def test_sweep_degrades_and_queues_when_the_manifest_is_broken(
    tmp_path: Path,
) -> None:
    """A broken manifest = the whole hooks estate unchecked. (0, 0) with a
    log line looks exactly like a clean week — it must be a QUEUE row."""
    store = _NullStore()

    ran, opened = await sweep_all_batteries(store, repo_root=tmp_path, run_id=1)

    assert (ran, opened) == (0, 1)
    (seed,) = store.seeds
    assert seed.repair_class == "battery_sweep_manifest"
    assert seed.status.value == "open"
    assert seed.action and seed.probe and seed.probe.startswith("cmd: ")
