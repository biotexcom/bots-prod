"""The shadow bundle: its manifest, what makes it admissible, and the overlay.

Pure unit tests — no DB, no git, no subprocess. Everything the ladder decides
BEFORE anything runs lives here (selfheal-hook-shadow §4.3/§4.4).
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from tooling.selfheal.engine.limits import FROZEN_LIMITS
from tooling.selfheal.engine.shadow_bundle import (
    STANZA_MARKER,
    ExpectedDivergence,
    RungTally,
    RungVerdict,
    ShadowManifest,
    ShadowStage,
    build_candidate_hooks_dir,
    bundle_dir,
    evaluate_rung,
    parse_shadow_events,
    read_manifest,
    tally_rung,
    validate_bundle,
    write_manifest,
)

_HOOK = ".claude/hooks/demo-gate.sh"
_BATTERY = "battery-demo.sh"
_CANDIDATE = f"""#!/bin/bash
{STANZA_MARKER} — do not edit)
. "${{0%/*}}/lib-demo.sh"
[ -n "${{HOOK_SHADOW_EXEC:-}}" ] && echo "HOOK_SHADOW_INTENDED: demo-tag" >&2
exit 0
"""


def _repo(
    tmp_path: Path,
    *,
    candidate: str = _CANDIDATE,
    divergences: list[dict[str, str]] | None = None,
    battery_text: str = "demo-tag",
    libs: tuple[str, ...] = ("lib-demo.sh",),
) -> Path:
    """A repo_root holding one live hook, one battery and one full bundle."""
    hooks = tmp_path / ".claude/hooks"
    (hooks / "shadows/demo-gate").mkdir(parents=True)
    (hooks / "demo-gate.sh").write_text("#!/bin/bash\nexit 0\n", encoding="utf-8")
    (hooks / "lib-demo.sh").write_text("#!/bin/bash\n", encoding="utf-8")
    (hooks / "shadows/demo-gate/demo-gate.sh").write_text(candidate, encoding="utf-8")
    for lib in libs:
        (hooks / "shadows/demo-gate" / lib).write_text(
            "#!/bin/bash\n", encoding="utf-8"
        )
    (hooks / "shadows/demo-gate/shadow.json").write_text(
        json.dumps(
            {
                "stage": "shadow",
                "repair_id": 457,
                "expected_divergences": (
                    [{"tag": "demo-tag", "description": "why"}]
                    if divergences is None
                    else divergences
                ),
            }
        ),
        encoding="utf-8",
    )
    batteries = tmp_path / "tooling/selfheal/batteries"
    batteries.mkdir(parents=True)
    (batteries / _BATTERY).write_text(battery_text, encoding="utf-8")
    return tmp_path


#: Every file `_repo` plants — enumerated rather than walked, because a raw
#: tree walk in tests is banned (it would also scan leftover worktree copies:
#: tests/test_tree_walk_helper_drift.py).
_PLANTED = (
    ".claude/hooks/demo-gate.sh",
    ".claude/hooks/lib-demo.sh",
    ".claude/hooks/shadows/demo-gate/demo-gate.sh",
    ".claude/hooks/shadows/demo-gate/lib-demo.sh",
    ".claude/hooks/shadows/demo-gate/shadow.json",
)


def _hooks_snapshot(repo: Path) -> dict[str, bytes]:
    return {
        name: (repo / name).read_bytes() for name in _PLANTED if (repo / name).is_file()
    }


def _problems(repo_root: Path) -> tuple[str, ...]:
    return validate_bundle(
        repo_root=repo_root,
        hook_path=_HOOK,
        battery_file=_BATTERY,
        stanza_marker=STANZA_MARKER,
    )


def test_read_manifest_rejects_an_unknown_stage(tmp_path: Path) -> None:
    """`enforce` is not an on-disk stage: the ENGINE swaps, the bundle only
    ever claims one of the two pre-enforce rungs."""
    bundle = tmp_path / "shadows/demo-gate"
    bundle.mkdir(parents=True)
    (bundle / "shadow.json").write_text(
        json.dumps({"stage": "enforce", "repair_id": 1}), encoding="utf-8"
    )

    with pytest.raises(ValueError, match="stage"):
        read_manifest(bundle)


def test_write_manifest_round_trips_every_conductor_stamp(tmp_path: Path) -> None:
    """The stamps only the conductor writes (I6) must survive a rewrite —
    a stage flip that dropped `old_sha` would disarm the enforce-swap check."""
    bundle = tmp_path / "shadows/demo-gate"
    bundle.mkdir(parents=True)
    written = ShadowManifest(
        stage=ShadowStage.WARN,
        repair_id=457,
        expected_divergences=(ExpectedDivergence(tag="t", description="d"),),
        old_sha="a" * 64,
        installed_at=datetime(2026, 8, 15, 3, 20, tzinfo=UTC),
        stage_since=datetime(2026, 8, 22, 3, 20, tzinfo=UTC),
    )

    write_manifest(bundle, written)

    assert read_manifest(bundle) == written


def test_validate_bundle_refuses_a_candidate_without_the_stanza(
    tmp_path: Path,
) -> None:
    """The candidate BECOMES the live hook at the enforce swap, and a
    stanza-less live hook can never be shadowed again (§4.2 grill 7)."""
    repo = _repo(tmp_path, candidate='#!/bin/bash\n. "${0%/*}/lib-demo.sh"\nexit 0\n')

    problems = _problems(repo)

    assert any("stanza" in problem for problem in problems), problems


def test_validate_bundle_refuses_a_declared_tag_the_candidate_never_emits(
    tmp_path: Path,
) -> None:
    """The anti-tag-spray belt (§4.4): a declaration the code cannot spend is
    a widened allowlist, not a divergence."""
    repo = _repo(tmp_path, divergences=[{"tag": "ghost-tag", "description": "d"}])

    problems = _problems(repo)

    assert any("ghost-tag" in problem for problem in problems), problems


def test_validate_bundle_refuses_a_declared_tag_with_no_battery_scenario(
    tmp_path: Path,
) -> None:
    """Every declared tag needs a scenario proving it fires exactly on its
    declared case — the `raise_on_mismatches` analog (§2a-3)."""
    repo = _repo(tmp_path, battery_text="nothing about the tag here")

    problems = _problems(repo)

    assert any("battery" in problem for problem in problems), problems


def test_validate_bundle_refuses_duplicate_tags(tmp_path: Path) -> None:
    """Two rows for one tag make the allowlist unreadable and let a second,
    unreviewed description ride in under a reviewed name."""
    repo = _repo(
        tmp_path,
        divergences=[
            {"tag": "demo-tag", "description": "one"},
            {"tag": "demo-tag", "description": "two"},
        ],
    )

    problems = _problems(repo)

    assert any("duplicate" in problem for problem in problems), problems


def test_validate_bundle_refuses_a_bundle_that_is_missing_a_sourced_lib(
    tmp_path: Path,
) -> None:
    """The bundle is the FULL candidate (design §3 row 3): a lib it sources but
    does not carry would be read from the LIVE hooks dir, so the candidate
    would run half-old code and its agreement would prove nothing."""
    repo = _repo(tmp_path, libs=())

    problems = _problems(repo)

    assert any("lib-demo.sh" in problem for problem in problems), problems


def test_a_sourced_lib_is_seen_through_the_dirname_idiom(tmp_path: Path) -> None:
    """Six of the twelve live decision hooks source their libs as
    `. "$(dirname "$0")/lib-x.sh"` — the quotes EMBEDDED in that idiom must
    not hide the lib from I8 (Post-work review: the old character class could
    not cross a quote, so those six hooks' libs were invisible and a bundle
    missing one was admitted, then errored on every real firing)."""
    candidate = (
        f"#!/bin/bash\n{STANZA_MARKER} — do not edit)\n"
        '. "$(dirname "$0")/lib-classify.sh"\n'
        '. "$(dirname "$0")"/lib-claim.sh\n'
        "exit 0\n"
    )
    repo = _repo(tmp_path, candidate=candidate, divergences=[], libs=())

    problems = _problems(repo)

    assert len(problems) == 2
    assert any("lib-classify.sh" in problem for problem in problems)
    assert any("lib-claim.sh" in problem for problem in problems)


def test_a_bundle_never_carries_the_dispatcher_itself(tmp_path: Path) -> None:
    """Invariant I8, mechanical. Every decision hook's stanza sources
    lib-hook-shadow.sh, so "carry every lib you source" would put a copy of the
    dispatcher in EVERY bundle — and the enforce swap installs a bundle's .sh
    files at their live names, so that copy would overwrite the live
    dispatcher. The lib never rides its own ladder, not even through a
    candidate for another hook."""
    repo = _repo(tmp_path)
    (repo / ".claude/hooks/shadows/demo-gate/lib-hook-shadow.sh").write_text(
        "#!/bin/bash\n", encoding="utf-8"
    )

    problems = _problems(repo)

    assert any("lib-hook-shadow.sh" in problem for problem in problems), problems


def test_the_dispatcher_is_not_a_lib_the_bundle_must_carry(tmp_path: Path) -> None:
    """The other side of the carve-out: a candidate carrying the stanza (and
    every candidate must) sources the dispatcher, and that is never a problem —
    it runs with HOOK_SHADOW_INNER=1, so its own stanza sources nothing."""
    candidate = (
        f"#!/bin/bash\n{STANZA_MARKER} — do not edit)\n"
        '. "${0%/*}/lib-hook-shadow.sh"\n'
        '[ -n "${HOOK_SHADOW_EXEC:-}" ] && echo "HOOK_SHADOW_INTENDED: demo-tag" >&2\n'
        "exit 0\n"
    )
    repo = _repo(tmp_path, candidate=candidate, libs=())

    assert _problems(repo) == ()


def test_validate_bundle_accepts_a_complete_bundle(tmp_path: Path) -> None:
    """Non-vacuity: the happy path returns no problems at all."""
    assert _problems(_repo(tmp_path)) == ()


def test_validate_bundle_refuses_a_bundle_that_is_not_there(tmp_path: Path) -> None:
    """The probe's RED before any fixer has run."""
    (tmp_path / ".claude/hooks").mkdir(parents=True)

    problems = _problems(tmp_path)

    assert any("no candidate bundle" in problem for problem in problems), problems


def test_build_candidate_hooks_dir_overlays_at_live_names(tmp_path: Path) -> None:
    """The battery must judge the candidate AS IF INSTALLED, so every bundle
    file lands at its live name and everything else is the real hooks dir."""
    repo = _repo(tmp_path)
    dest = tmp_path / "overlay"

    hooks_dir = build_candidate_hooks_dir(
        hooks_dir=repo / ".claude/hooks", hook_path=_HOOK, dest=dest
    )

    assert hooks_dir == dest / ".claude/hooks"
    assert (hooks_dir / "demo-gate.sh").read_text(encoding="utf-8") == _CANDIDATE
    # an untouched neighbour rides through unchanged...
    assert (hooks_dir / "lib-demo.sh").exists()
    # ...and so does the bundle itself, so a battery can still reach it.
    assert (hooks_dir / "shadows/demo-gate/shadow.json").exists()


def test_build_candidate_hooks_dir_leaves_the_source_untouched(tmp_path: Path) -> None:
    """A judge that mutated the tree it judges would be no judge at all."""
    repo = _repo(tmp_path)
    live = repo / ".claude/hooks/demo-gate.sh"
    before = _hooks_snapshot(repo)

    build_candidate_hooks_dir(
        hooks_dir=repo / ".claude/hooks", hook_path=_HOOK, dest=tmp_path / "overlay"
    )

    assert _hooks_snapshot(repo) == before
    assert live.read_text(encoding="utf-8") == "#!/bin/bash\nexit 0\n"


def test_bundle_dir_is_named_after_the_hook(tmp_path: Path) -> None:
    assert bundle_dir(tmp_path, _HOOK) == tmp_path / "shadows/demo-gate"


# --- the event log and the rung evaluator (T7) -------------------------------


def _event(
    verdict: str, *, hook: str = "demo-gate", ts: str = "2026-08-15T03:20:00Z"
) -> str:
    return json.dumps(
        {
            "ts": ts,
            "hook": hook,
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


def test_a_malformed_line_is_skipped_not_fatal() -> None:
    """Concurrent O_APPEND writers can in principle tear a line; one torn line
    must cost one event, never the whole window."""
    lines = [_event("agree"), '{"ts":"2026-08-15T0', _event("intended")]

    events = parse_shadow_events(lines, hook="demo-gate")

    assert [e.verdict for e in events] == ["agree", "intended"]


def test_events_of_another_hook_are_not_counted() -> None:
    """One log holds every hook's firings; a rung is judged per hook."""
    lines = [_event("agree"), _event("disagree", hook="other-gate")]

    events = parse_shadow_events(lines, hook="demo-gate")

    assert [e.hook for e in events] == ["demo-gate"]


def test_events_before_the_window_are_not_counted() -> None:
    """The window opens at the LAST stage transition, so the rung a candidate
    already spent cannot be re-spent on the next one."""
    lines = [
        _event("agree", ts="2026-08-01T00:00:00Z"),
        _event("agree", ts="2026-08-20T00:00:00Z"),
    ]

    tally = tally_rung(
        parse_shadow_events(lines, hook="demo-gate"),
        since=datetime(2026, 8, 10, tzinfo=UTC),
    )

    assert tally.firings == 1


def test_an_event_at_the_stage_transition_instant_is_in_the_new_window() -> None:
    """`since` is the stage flip's own stamp; a firing logged at that exact
    instant belongs to the NEW rung, not the spent one."""
    lines = [_event("agree", ts="2026-08-10T00:00:00+00:00")]

    tally = tally_rung(
        parse_shadow_events(lines, hook="demo-gate"),
        since=datetime(2026, 8, 10, tzinfo=UTC),
    )

    assert tally.firings == 1


def test_a_tally_counts_every_verdict_in_its_own_bucket() -> None:
    lines = [
        _event("agree"),
        _event("intended"),
        _event("disagree"),
        _event("cand_error"),
        _event("cand_timeout"),
    ]

    tally = tally_rung(
        parse_shadow_events(lines, hook="demo-gate"),
        since=datetime(2026, 8, 1, tzinfo=UTC),
    )

    assert tally.firings == 5
    assert (tally.agreements, tally.intended) == (1, 1)
    assert (tally.disagreements, tally.errors) == (1, 2)


def test_zero_firings_never_divides_by_zero() -> None:
    assert RungTally().intended_share == 0.0


def test_a_tally_that_does_not_partition_its_firings_is_refused() -> None:
    """`firings` is the sum of the four buckets by construction; a hand-built
    tally that disagrees would make every rung gate read a different window."""
    with pytest.raises(ValueError, match="partition"):
        RungTally(firings=10, agreements=1)


def test_a_rung_verdict_reason_must_match_its_cleanliness() -> None:
    """clean <=> no reason — the sentence IS the unclean signal (it reaches
    the owner's report verbatim), so the two fields may never disagree."""
    with pytest.raises(ValueError, match="reason"):
        RungVerdict(clean=True, reason="but a gate failed")
    with pytest.raises(ValueError, match="reason"):
        RungVerdict(clean=False, reason="")


@pytest.mark.parametrize(
    ("tally", "age_days", "clean", "gate"),
    [
        (RungTally(firings=49, agreements=49), 30.0, False, "firings"),
        (RungTally(firings=50, agreements=50), 30.0, True, ""),
        (RungTally(firings=50, agreements=50), 6.9, False, "days"),
        (RungTally(firings=50, agreements=50), 7.0, True, ""),
        (
            RungTally(firings=99, agreements=98, disagreements=1),
            30.0,
            False,
            "disagree",
        ),
        (RungTally(firings=50, agreements=47, errors=3), 30.0, True, ""),
        (RungTally(firings=50, agreements=46, errors=4), 30.0, False, "error"),
        (RungTally(firings=50, agreements=40, intended=10), 30.0, True, ""),
        (RungTally(firings=50, agreements=39, intended=11), 30.0, False, "declared"),
    ],
)
def test_every_rung_gate_is_pinned_on_both_sides(
    tally: RungTally, age_days: float, clean: bool, gate: str
) -> None:
    """Each threshold, one step either side of it — the numbers are derived
    from the tallies beside them (intended 10/50 = 0.20 clean, 11/50 = 0.22)."""
    verdict = evaluate_rung(tally, age_days=age_days, limits=FROZEN_LIMITS)

    assert verdict.clean is clean
    assert gate in verdict.reason


def test_a_clean_verdict_carries_no_reason() -> None:
    verdict = evaluate_rung(
        RungTally(firings=50, agreements=50), age_days=30.0, limits=FROZEN_LIMITS
    )

    assert (verdict.clean, verdict.reason) == (True, "")


def test_an_unclean_verdict_names_exactly_one_failing_gate() -> None:
    """The reason is what the report and `meta.shadow` show the owner, so it
    is ONE sentence about the gate that actually stopped the promotion."""
    verdict = evaluate_rung(
        RungTally(firings=3, agreements=2, disagreements=1),
        age_days=0.5,
        limits=FROZEN_LIMITS,
    )

    assert verdict.clean is False
    assert verdict.reason.count(".") <= 1
    assert "disagree" in verdict.reason
