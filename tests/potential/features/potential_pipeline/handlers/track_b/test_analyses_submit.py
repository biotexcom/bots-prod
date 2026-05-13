"""analyses_submit router structure (S25 Bug 12 — direct save, no DatePicker)."""

from __future__ import annotations

from potential.features.potential_pipeline.handlers.track_b.analyses_submit import (
    create_analyses_submit_router,
)


def test_router_has_name() -> None:
    router = create_analyses_submit_router()
    assert router.name == "analyses_submit"


def test_router_has_single_handler() -> None:
    """S25 Bug 12: single direct-save handler, no DatePicker flow."""
    router = create_analyses_submit_router()
    assert len(router.callback_query.handlers) == 1
