"""Finale (Финал) handlers — Ветка A (joined) + Ветка B (not-joined).

Phase S6 Phase 6 lands the joined-program flow + sub-card.
Phase S6 Phase 7 (this module's `not_joined_flow.py`) lands the
TextInputWithLLMFlow consumer for `[🏁❌ Не попала в программу]`.
"""

from __future__ import annotations

from aiogram import Router

from potential.features.potential_pipeline.handlers.finale.not_joined_flow import (
    FinaleNotJoinedSG,
    create_finale_not_joined_router,
)


def setup_finale_routers(parent: Router) -> tuple[Router, type[FinaleNotJoinedSG]]:
    """Build the not-joined router + return its StatesGroup for ContentFilter wiring.

    Caller (handlers/__init__.py::register_all) is responsible for attaching the
    text-only `ContentFilterMiddleware` to the returned router on its
    `waiting_input` and `waiting_manual` states. The signature returns both so
    the caller doesn't have to import the SG separately.

    The Phase 6 joined-program callback handler (single-event, no FSM) is
    registered here too once that file lands — it will share the same parent
    router via `parent.include_router(...)`.
    """
    return create_finale_not_joined_router(), FinaleNotJoinedSG


__all__ = [
    "FinaleNotJoinedSG",
    "create_finale_not_joined_router",
    "setup_finale_routers",
]
