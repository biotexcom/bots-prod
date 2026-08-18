"""FROZEN limits config (design D22, owner-set 2026-07-20).

The fields above the "engineering defaults" line are the OWNER's numbers -
changed only via an evidenced retro or his word, never ad-hoc (SkillOpt
recipe-brittleness lesson). The rest are engineering defaults (not
owner-pinned). The drift-lock tests pin the owner numbers so an edit here
goes red without its paired evidence edit.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class EngineLimits:
    """Every ceiling the conductor's numbers must respect, in one immutable
    place. Most are read at runtime; the hard ceiling is enforced
    structurally in `__post_init__` and pinned by the drift-lock test."""

    # --- owner-frozen (D22 §LIMITS 1-6, plus the home-lane pair below) ---
    concurrent_fixers: int = 4
    concurrent_fixers_ceiling: int = 6
    repairs_per_run: int = 12
    attempts_per_repair: int = 2
    run_wall_clock_s: int = 3 * 60 * 60
    # owner 2026-08-04: 40 -> 70 (run 18 proved 17 tasks fit in $43.87).
    run_budget_usd: float = 70.0
    max_turns_per_session: int = 150
    # owner 2026-08-05 (selfheal-f6-passport-leg): the HOME lane's own two
    # caps — his numbers, not engineering defaults. 4 was picked over 8 and 2:
    # owner 2026-08-05: 4 (27 home dirs ≈ a 7-week round). owner 2026-08-18
    # (selfheal-f7a): 4 -> 8 — per-part grain would push a full round past six
    # months, which is the appearance of supervision. f7b re-counts the parts
    # that still restate a volatile fact and tunes this to an eight-week round.
    #
    # The $8 stays as it is — owner 2026-08-18, «оставь как есть 8 долларов
    # сейчас» — so the MONEY now binds before the count: at ~$1.5 an audit
    # about five run per Saturday and the rest are honestly counted `skipped`
    # with `home_lane_budget_stop`. That is the intended shape, not a defect.
    # Both meter the HOME lane only — `run_budget_usd` still meters the repair
    # loop alone, so a passport sweep can never starve Saturday's repo repairs.
    home_skill_repairs_per_run: int = 8
    home_skill_budget_usd: float = 8.0
    # --- engineering defaults (ф3) ---
    fixer_timeout_s: int = 45 * 60
    verifier_timeout_s: int = 10 * 60
    retro_timeout_s: int = 90 * 60
    # --- engineering defaults (ф4): per-WORK spend caps. These meter the
    # works legs only; `run_budget_usd` above still meters the REPAIR LOOP
    # alone (split accounting), so these can never shrink Saturday's
    # repair capacity. Owner report 🟡 — set without owner numbers.
    retro_budget_usd: float = 8.0
    mock_sync_budget_usd: float = 3.0
    checkup_budget_usd: float = 2.0
    # --- engineering defaults (selfheal-hook-shadow §4.7): the shadow ladder's
    # promotion window. A rung is clean only when ALL of the first four hold,
    # and one Saturday cadence then gives install -> warn -> enforce in ~2
    # weeks, fully automatic.
    #: Days since the LAST stage transition before a rung may promote — never
    #: below the weekly cadence, or one window could promote twice.
    shadow_min_days_per_rung: int = 7
    #: Real firings in the window. Below this the sample says nothing.
    shadow_min_firings_per_rung: int = 50
    #: Candidate errors/timeouts tolerated per rung. They are noise, not
    #: semantics (§4.4), so they block promotion instead of killing.
    shadow_error_budget: int = 3
    #: Ceiling on the DECLARED-divergence share of a rung's firings: the
    #: defects this lane repairs are edge-shaped, so an "expected" divergence
    #: that dominates real traffic means the declaration is too broad.
    shadow_intended_share_max: float = 0.20
    #: Live shadows at once — latency is paid only on shadowed hooks.
    shadow_max_live: int = 4
    #: A candidate that never fills its window ages out and parks honestly
    #: rather than riding forever (grill 8, zombie shadows).
    shadow_max_age_weeks: int = 8

    def __post_init__(self) -> None:
        if self.concurrent_fixers > self.concurrent_fixers_ceiling:
            raise ValueError(
                "concurrent_fixers exceeds the owner's hard ceiling "
                f"({self.concurrent_fixers} > {self.concurrent_fixers_ceiling})"
            )


FROZEN_LIMITS = EngineLimits()
