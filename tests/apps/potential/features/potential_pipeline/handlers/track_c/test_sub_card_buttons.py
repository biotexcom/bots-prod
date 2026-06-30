"""Track C sub-card BACK + DONE + RESCHEDULE + CANCEL router structure.

Regression for PM-S6-0b: each button reads `contact_id` from
`cb.callback_data` (no FSM dependency).
"""

from __future__ import annotations

from apps.potential.features.potential_pipeline.callbacks import (
    TrackCSub,
    TrackCSubAction,
)
from apps.potential.features.potential_pipeline.handlers.track_c.other_cancel_flow import (  # noqa: E501
    create_other_cancel_flow_router,
)
from apps.potential.features.potential_pipeline.handlers.track_c.other_complete import (
    create_other_complete_router,
)
from apps.potential.features.potential_pipeline.handlers.track_c.other_reschedule_picker import (  # noqa: E501
    create_other_reschedule_router,
)
from apps.potential.features.potential_pipeline.handlers.track_c.sub_card_buttons import (  # noqa: E501
    create_sub_card_buttons_track_c_router,
)


def test_sub_card_back_router_has_one_handler() -> None:
    router = create_sub_card_buttons_track_c_router()
    assert len(router.callback_query.handlers) == 1


def test_other_complete_router_has_three_handlers() -> None:
    """S25 Bug 7: entry + calendar + cancel = 3 handlers."""
    router = create_other_complete_router()
    assert len(router.callback_query.handlers) == 3


def test_other_reschedule_picker_has_4_own_handlers() -> None:
    parent = create_other_reschedule_router()
    own = parent.callback_query.handlers
    # parent: stage1_confirm + stage1_cancel + stage2_calendar_step + stage2_cancel = 4.
    assert len(own) == 4
    sub_routers = parent.sub_routers
    assert len(sub_routers) == 1
    sub_handlers = sub_routers[0].callback_query.handlers
    assert len(sub_handlers) == 1  # libs/flows date_picker entry


def test_other_cancel_flow_has_compound_handlers() -> None:
    """S53: stage1_confirm + stage1 cancel + stage2 calendar + stage2 cancel."""
    parent = create_other_cancel_flow_router()
    own = parent.callback_query.handlers
    assert len(own) == 4


def test_back_button_callback_data_carries_contact_id() -> None:
    """Pin the contract that contact_id ships in callback_data, not FSM."""
    cid = 9_223_372_036_854_775_807
    packed = TrackCSub(action=TrackCSubAction.OTHER_BACK, contact_id=cid).pack()
    parsed = TrackCSub.unpack(packed)
    assert parsed.contact_id == cid
    assert parsed.action is TrackCSubAction.OTHER_BACK


def test_all_4_actions_packed_under_64_bytes() -> None:
    """Regression PM-S6-0b: every sub-card click survives Telegram limit even
    at int64 max contact_id."""
    cid = 9_223_372_036_854_775_807
    for action in TrackCSubAction:
        packed = TrackCSub(action=action, contact_id=cid).pack()
        assert len(packed.encode("utf-8")) <= 64
