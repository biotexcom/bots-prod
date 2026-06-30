"""Track B sub-card back-button router structure regression."""

from __future__ import annotations

from apps.potential.features.potential_pipeline.handlers.track_b.sub_card_buttons import (  # noqa: E501
    create_sub_card_buttons_track_b_router,
)


def test_router_has_five_handlers() -> None:
    router = create_sub_card_buttons_track_b_router()
    handlers = router.callback_query.handlers
    # WAITING_BACK + RESULT_BACK + TREATMENT_BACK + DONOR_BACK + DONOR_OK = 5.
    assert len(handlers) == 5
