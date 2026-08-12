"""Drift-lock on the owner-frozen engine limits (design D22)."""

from __future__ import annotations

from tooling.selfheal.engine.limits import FROZEN_LIMITS


def test_owner_frozen_numbers_match_design_d22() -> None:
    # FROZEN (owner-set 2026-07-20). Changing ANY value here requires an
    # evidenced retro + the owner's word — update design citation too.
    # run_budget_usd 10 -> 20 (owner 2026-08-01), 20 -> 40, 40 -> 70
    # (owner 2026-08-04: run 18 proved 17 tasks fit in $43.87); before that:
    # runs 10/11 both budget-stopped at ~$21 with two-thirds of the batch unrun).
    assert FROZEN_LIMITS.concurrent_fixers == 4
    assert FROZEN_LIMITS.concurrent_fixers_ceiling == 6
    assert FROZEN_LIMITS.repairs_per_run == 12
    assert FROZEN_LIMITS.attempts_per_repair == 2
    assert FROZEN_LIMITS.run_wall_clock_s == 3 * 60 * 60
    assert FROZEN_LIMITS.run_budget_usd == 70.0
    assert FROZEN_LIMITS.max_turns_per_session == 150


def test_owner_set_home_lane_caps() -> None:
    # FROZEN (owner-set 2026-08-05, selfheal-f6-passport-leg). NOT engineering
    # defaults: the owner picked 4 over 8 and 2 ("keep 4") — 27 home skills at
    # 4 per Saturday is a full re-check round in ~7 weeks with a small nightly
    # draw on the shared rate limit — and approved $8 ("agreed") as the crash
    # barrier, not the working limit (4 audits at ~$1.5 ≈ $6, so the COUNT is
    # what normally binds). Changing either needs his word.
    assert FROZEN_LIMITS.home_skill_repairs_per_run == 4
    assert FROZEN_LIMITS.home_skill_budget_usd == 8.0


def test_engineering_defaults_are_sane() -> None:
    assert 0 < FROZEN_LIMITS.decoys_per_run <= 3
    assert FROZEN_LIMITS.fixer_timeout_s < FROZEN_LIMITS.run_wall_clock_s
    assert FROZEN_LIMITS.verifier_timeout_s <= 900
    assert FROZEN_LIMITS.concurrent_fixers <= FROZEN_LIMITS.concurrent_fixers_ceiling


def test_works_budget_caps_are_engineering_defaults() -> None:
    # ф4 engineering picks (NOT owner numbers): each work carries its own
    # `--max-budget-usd`. They meter the works legs only — the owner's
    # $70 run_budget_usd still meters the REPAIR LOOP alone (split accounting).
    assert FROZEN_LIMITS.retro_budget_usd == 8.0
    assert FROZEN_LIMITS.mock_sync_budget_usd == 3.0
    assert FROZEN_LIMITS.checkup_budget_usd == 2.0


def test_works_caps_never_silently_consume_the_owner_repair_budget() -> None:
    # the split model made structural: works caps are independent of the cap
    # the repair loop meters, so raising one can never shrink the other.
    assert FROZEN_LIMITS.run_budget_usd == 70.0
    assert FROZEN_LIMITS.retro_budget_usd < FROZEN_LIMITS.run_budget_usd


def test_shadow_ladder_knobs_are_engineering_defaults() -> None:
    # Engineering picks born with the selfheal-hook-shadow design (§4.7), NOT
    # owner numbers: one Saturday cadence gives install -> warn -> enforce in
    # ~2 weeks. Changing one needs evidence, not the owner's word.
    assert FROZEN_LIMITS.shadow_min_days_per_rung == 7
    assert FROZEN_LIMITS.shadow_min_firings_per_rung == 50
    assert FROZEN_LIMITS.shadow_error_budget == 3
    assert FROZEN_LIMITS.shadow_intended_share_max == 0.20
    assert FROZEN_LIMITS.shadow_max_live == 4
    assert FROZEN_LIMITS.shadow_max_age_weeks == 8


def test_a_rung_cannot_be_shorter_than_the_saturday_cadence() -> None:
    # A rung shorter than 7 days could promote twice in one week off ONE window.
    assert FROZEN_LIMITS.shadow_min_days_per_rung >= 7
    assert FROZEN_LIMITS.shadow_max_live <= FROZEN_LIMITS.concurrent_fixers
