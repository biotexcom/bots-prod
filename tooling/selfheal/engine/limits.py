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
    # 27 home skills at 4 per Saturday is a full re-check round in ~7 weeks
    # with a small nightly draw on the shared rate limit. $8 is the crash
    # barrier, not the working limit (4 audits at ~$1.5 ≈ $6, so the COUNT is
    # what normally binds). Both meter the HOME lane only — `run_budget_usd`
    # still meters the repair loop alone, so a passport sweep can never
    # starve Saturday's repo repairs.
    home_skill_repairs_per_run: int = 4
    home_skill_budget_usd: float = 8.0
    # --- engineering defaults (ф3; K per D29-C3 is not owner-pinned) ---
    decoys_per_run: int = 1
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

    def __post_init__(self) -> None:
        if self.concurrent_fixers > self.concurrent_fixers_ceiling:
            raise ValueError(
                "concurrent_fixers exceeds the owner's hard ceiling "
                f"({self.concurrent_fixers} > {self.concurrent_fixers_ceiling})"
            )


FROZEN_LIMITS = EngineLimits()
