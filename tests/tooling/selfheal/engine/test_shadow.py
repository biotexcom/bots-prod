"""The candidate judge and the `--admit` probe (selfheal-hook-shadow §4.6/C5)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tooling.selfheal.engine import shadow as shadow_module
from tooling.selfheal.engine.batteries import BatteryEntry
from tooling.selfheal.engine.shadow import admit_candidate, shadow_lane_for
from tooling.selfheal.engine.shadow_bundle import STANZA_MARKER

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
    before = {
        path.relative_to(repo): path.read_bytes()
        for path in sorted(repo.rglob("*"))
        if path.is_file()
    }

    admit_candidate(repo_root=repo, hook_path=_HOOK)

    after = {
        path.relative_to(repo): path.read_bytes()
        for path in sorted(repo.rglob("*"))
        if path.is_file()
    }
    assert after == before
