"""The battery contract: manifest, runner, green/red/error, HOOKS_DIR."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tooling.selfheal.engine.batteries import (
    BatteryEntry,
    battery_for_hook,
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
