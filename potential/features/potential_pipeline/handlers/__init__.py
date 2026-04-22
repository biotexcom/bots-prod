"""Potential pipeline handlers — register all sub-routers on the parent."""

from aiogram import Router

from libs.middleware import ContentFilterMiddleware
from libs.middleware.dialog.content_filter import ContentRule
from libs.templates.content_filter import ContentFilterTemplates
from potential.features.potential_pipeline.handlers.card import create_card_router
from potential.features.potential_pipeline.handlers.list import create_list_router
from potential.features.potential_pipeline.handlers.start import (
    create_start_router,
)
from potential.features.potential_pipeline.handlers.track_a.coke_start_picker import (
    create_coke_start_router,
)
from potential.features.potential_pipeline.handlers.track_a.coke_stop_flow import (
    CokeStopSG,
    create_coke_stop_router,
)
from potential.features.potential_pipeline.handlers.track_a.period_cancel_flow import (
    PeriodCancelSG,
    create_period_cancel_router,
)
from potential.features.potential_pipeline.handlers.track_a.period_reschedule_picker import (  # noqa: E501
    create_period_reschedule_router,
)
from potential.features.potential_pipeline.handlers.track_a.period_waiting_picker import (  # noqa: E501
    create_period_waiting_router,
)
from potential.features.potential_pipeline.handlers.track_a.sub_card_buttons import (
    create_period_sub_card_router,
)


def _state_key(state_obj: object) -> str:
    """Assert-and-narrow State.state (aiogram typed as str | None)."""
    from aiogram.fsm.state import State

    assert isinstance(state_obj, State)
    assert state_obj.state is not None
    return state_obj.state


def register_all(parent: Router) -> None:
    """Include all sub-routers on the parent `potential_pipeline` router."""
    # S2: start / list / card — callback-only routers. No ContentFilterMiddleware.
    parent.include_router(create_start_router())
    parent.include_router(create_list_router())
    parent.include_router(create_card_router())

    # S4 Track A: 3 DatePicker routers + 1 sub-card buttons — callback-only.
    parent.include_router(create_period_sub_card_router())
    parent.include_router(create_coke_start_router())
    parent.include_router(create_period_reschedule_router())
    parent.include_router(create_period_waiting_router())

    # S4 Track A text-input routers — attach ContentFilterMiddleware per-router
    # so stray photos/stickers in FSM waiting_* states are filtered with the
    # "send text" reply; non-waiting_* states use the soft menu-buttons fallback.
    period_cancel_mw = ContentFilterMiddleware(
        default_msg=ContentFilterTemplates.use_menu_buttons(),
        rules={
            _state_key(PeriodCancelSG.waiting_input): ContentRule(
                allowed=frozenset({"text"}),
                error_msg=ContentFilterTemplates.send_text(),
            ),
            _state_key(PeriodCancelSG.waiting_manual): ContentRule(
                allowed=frozenset({"text"}),
                error_msg=ContentFilterTemplates.send_text(),
            ),
        },
    )
    period_cancel_router = create_period_cancel_router()
    period_cancel_router.message.outer_middleware(period_cancel_mw)
    parent.include_router(period_cancel_router)

    coke_stop_mw = ContentFilterMiddleware(
        default_msg=ContentFilterTemplates.use_menu_buttons(),
        rules={
            _state_key(CokeStopSG.waiting_input): ContentRule(
                allowed=frozenset({"text"}),
                error_msg=ContentFilterTemplates.send_text(),
            ),
            _state_key(CokeStopSG.waiting_manual): ContentRule(
                allowed=frozenset({"text"}),
                error_msg=ContentFilterTemplates.send_text(),
            ),
        },
    )
    coke_stop_router = create_coke_stop_router()
    coke_stop_router.message.outer_middleware(coke_stop_mw)
    parent.include_router(coke_stop_router)
