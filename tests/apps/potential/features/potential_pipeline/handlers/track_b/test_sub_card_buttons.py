"""Track B sub-card back-button router structure regression."""

from __future__ import annotations

from apps.potential.features.potential_pipeline.handlers.track_b.sub_card_buttons import (  # noqa: E501
    create_sub_card_buttons_track_b_router,
)


def test_router_has_three_handlers() -> None:
    router = create_sub_card_buttons_track_b_router()
    handlers = router.callback_query.handlers
    # RESULT_BACK + TREATMENT_BACK + DONOR_BACK + DONOR_OK = 4
    # (WAITING_BACK died with the 1d D5b waiting sub-card).
    # fix-2 change 15 killed the donor-verdict entry; post-work removed the
    # orphaned donor_back too → RESULT_BACK + TREATMENT_BACK survive.
    assert len(handlers) == 2
