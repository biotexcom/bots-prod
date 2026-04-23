"""analyses_submit router structure regression."""

from __future__ import annotations

from potential.features.potential_pipeline.handlers.track_b.analyses_submit import (
    create_analyses_submit_router,
)


def test_router_has_one_handler() -> None:
    router = create_analyses_submit_router()
    handlers = router.callback_query.handlers
    assert len(handlers) == 1
