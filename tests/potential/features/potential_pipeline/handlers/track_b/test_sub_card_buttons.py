"""Track B sub-card back-button router structure regression."""

from __future__ import annotations

from potential.features.potential_pipeline.handlers.track_b.sub_card_buttons import (
    create_sub_card_buttons_track_b_router,
)


def test_router_has_three_back_handlers() -> None:
    router = create_sub_card_buttons_track_b_router()
    handlers = router.callback_query.handlers
    # WAITING_BACK + RESULT_BACK + TREATMENT_BACK = 3.
    assert len(handlers) == 3
