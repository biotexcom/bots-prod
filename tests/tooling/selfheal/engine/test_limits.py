"""Drift-lock on the owner-frozen engine limits (design D22)."""

from __future__ import annotations

from tooling.selfheal.engine.limits import FROZEN_LIMITS


def test_owner_frozen_numbers_match_design_d22() -> None:
    # FROZEN (owner-set 2026-07-20). Changing ANY value here requires an
    # evidenced retro + the owner's word — update design citation too.
    assert FROZEN_LIMITS.concurrent_fixers == 4
    assert FROZEN_LIMITS.concurrent_fixers_ceiling == 6
    assert FROZEN_LIMITS.repairs_per_run == 12
    assert FROZEN_LIMITS.attempts_per_repair == 2
    assert FROZEN_LIMITS.run_wall_clock_s == 3 * 60 * 60
    assert FROZEN_LIMITS.run_budget_usd == 10.0
    assert FROZEN_LIMITS.max_turns_per_session == 150


def test_engineering_defaults_are_sane() -> None:
    assert 0 < FROZEN_LIMITS.decoys_per_run <= 3
    assert FROZEN_LIMITS.fixer_timeout_s < FROZEN_LIMITS.run_wall_clock_s
    assert FROZEN_LIMITS.verifier_timeout_s <= 900
    assert FROZEN_LIMITS.concurrent_fixers <= FROZEN_LIMITS.concurrent_fixers_ceiling
