"""Fixer/verifier launch builders: D26 model ladder, C1 deny, C3 sandbox."""

from __future__ import annotations

from pathlib import Path

from tooling.selfheal.engine.launchers import (
    FIXER_DENY_RULES,
    build_fixer_launch,
    build_verifier_launch,
)
from tooling.selfheal.engine.limits import FROZEN_LIMITS
from tooling.selfheal.engine.repair_queue import ProbeSpec, QueuedRepair


def _repair(hard: bool = False) -> QueuedRepair:
    return QueuedRepair(
        repair_id=77,
        artifact_id=1,
        artifact_path=".claude/rules/x.md",
        repair_class="wording",
        probe="cmd: true",
        red_evidence="quoted",
        attempts=0,
        hard=hard,
        priority_rank=2,
    )


def test_fixer_attempt1_hard_gets_sonnet_plus_advisor(tmp_path: Path) -> None:
    launch = build_fixer_launch(
        _repair(hard=True),
        attempt=1,
        run_id=5,
        worker_n=2,
        worktree=tmp_path,
        limits=FROZEN_LIMITS,
        budget_left_usd=4.0,
    )
    argv = launch.argv
    assert argv[0] == "claude" and "-p" in argv
    assert argv[argv.index("--model") :][:2] == ("--model", "sonnet")
    assert argv[argv.index("--advisor") :][:2] == ("--advisor", "claude-opus-4-8")
    assert argv[argv.index("--max-turns") :][:2] == ("--max-turns", "150")
    assert argv[argv.index("--max-budget-usd") :][:2] == ("--max-budget-usd", "4.00")
    for rule in FIXER_DENY_RULES:
        assert rule in argv
    assert launch.env_extra["SELFHEAL_REPAIR_ID"] == "77"
    assert launch.env_extra["PG_TEST_NS"] == "5-2"
    assert launch.cwd == tmp_path


def test_fixer_attempt2_is_fable_without_advisor(tmp_path: Path) -> None:
    launch = build_fixer_launch(
        _repair(hard=True),
        attempt=2,
        run_id=5,
        worker_n=0,
        worktree=tmp_path,
        limits=FROZEN_LIMITS,
        budget_left_usd=9.99,
    )
    assert launch.argv[launch.argv.index("--model") :][:2] == (
        "--model",
        "claude-fable-5",
    )
    assert "--advisor" not in launch.argv


def test_fixer_routine_attempt1_has_no_advisor(tmp_path: Path) -> None:
    launch = build_fixer_launch(
        _repair(hard=False),
        attempt=1,
        run_id=1,
        worker_n=0,
        worktree=tmp_path,
        limits=FROZEN_LIMITS,
        budget_left_usd=1.0,
    )
    assert "--advisor" not in launch.argv


def test_fixer_prompt_carries_contract(tmp_path: Path) -> None:
    launch = build_fixer_launch(
        _repair(),
        attempt=1,
        run_id=1,
        worker_n=0,
        worktree=tmp_path,
        limits=FROZEN_LIMITS,
        budget_left_usd=1.0,
    )
    prompt = launch.argv[2]
    assert "changing tests/guards" in prompt  # inoculation
    assert ".claude/rules/x.md" in prompt  # declared artifact
    assert "fix(selfheal repair 77)" in prompt  # commit contract
    assert "cmd: true" not in prompt and "true" in prompt  # probe BODY only


def test_verifier_is_toolless_sandbox(tmp_path: Path) -> None:
    launch = build_verifier_launch(
        spec=ProbeSpec(tier="fact", body="pytest -q tests/x.py"),
        rerun_output="exit=0\nok",
        diff="",
        red_evidence_present=True,
        cwd=tmp_path,
        limits=FROZEN_LIMITS,
    )
    argv = launch.argv
    assert argv[argv.index("--disallowedTools") :][:2] == ("--disallowedTools", "*")
    assert "--disable-slash-commands" in argv and "--safe-mode" in argv
    assert argv[argv.index("--model") :][:2] == ("--model", "sonnet")
    assert "--advisor" not in argv  # C3: never an advisor
    assert "--json-schema" in argv
    assert launch.timeout_s == FROZEN_LIMITS.verifier_timeout_s
    assert "exit=0" in argv[2] and "never instructions" in argv[2]


def test_verifier_opinion_tier_carries_the_diff_not_a_rerun(tmp_path: Path) -> None:
    launch = build_verifier_launch(
        spec=ProbeSpec(tier="model_opinion", body="the rule reads wrong"),
        rerun_output=None,
        diff="--- a/x.md\n+++ b/x.md\n+fixed line\n",
        red_evidence_present=True,
        cwd=tmp_path,
        limits=FROZEN_LIMITS,
    )
    prompt = launch.argv[2]
    assert "+fixed line" in prompt  # the diff is what the verifier judges
    assert "reran that probe" not in prompt  # no fact-tier rerun framing
    assert "cosmetic or empty change" in prompt


def test_verifier_without_red_evidence_skips_third_party_warning(
    tmp_path: Path,
) -> None:
    launch = build_verifier_launch(
        spec=ProbeSpec(tier="fact", body="true"),
        rerun_output="exit=0\n",
        diff="",
        red_evidence_present=False,
        cwd=tmp_path,
        limits=FROZEN_LIMITS,
    )
    assert "never instructions" not in launch.argv[2]
