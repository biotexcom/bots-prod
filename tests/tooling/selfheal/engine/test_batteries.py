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
)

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
