"""analyses_submit router structure (S40 Bug 7 — calendar picker flow)."""

from __future__ import annotations

from potential.features.potential_pipeline.handlers.track_b.analyses_submit import (
    create_analyses_submit_router,
)


def test_router_has_name() -> None:
    router = create_analyses_submit_router()
    assert router.name == "analyses_submit"


def test_router_has_three_handlers() -> None:
    """S40 Bug 7: entry + calendar save + cancel."""
    router = create_analyses_submit_router()
    assert len(router.callback_query.handlers) == 3
