"""FROZEN limits config (design D22, owner-set 2026-07-20).

The first seven fields are the OWNER's numbers - changed only via an
evidenced retro, never ad-hoc (SkillOpt recipe-brittleness lesson). The rest
are engineering defaults (not owner-pinned). The drift-lock test pins the
owner numbers so an edit here goes red without its paired evidence edit.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class EngineLimits:
    """Every ceiling the conductor enforces, in one immutable place."""

    # --- owner-frozen (D22 §LIMITS 1-6) ---
    concurrent_fixers: int = 4
    concurrent_fixers_ceiling: int = 6
    repairs_per_run: int = 12
    attempts_per_repair: int = 2
    run_wall_clock_s: int = 3 * 60 * 60
    run_budget_usd: float = 10.0
    max_turns_per_session: int = 150
    # --- engineering defaults (ф3; K per D29-C3 is not owner-pinned) ---
    decoys_per_run: int = 1
    fixer_timeout_s: int = 45 * 60
    verifier_timeout_s: int = 10 * 60
    retro_timeout_s: int = 90 * 60


FROZEN_LIMITS = EngineLimits()
