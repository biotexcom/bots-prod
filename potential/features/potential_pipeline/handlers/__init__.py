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
from potential.features.potential_pipeline.handlers.track_b.analyses_cancel_flow import (  # noqa: E501
    AnalysesCancelSG,
    create_analyses_cancel_flow_router,
)
from potential.features.potential_pipeline.handlers.track_b.analyses_picker import (
    create_analyses_picker_router,
)
from potential.features.potential_pipeline.handlers.track_b.analyses_reschedule_picker import (  # noqa: E501
    create_analyses_reschedule_router,
)
from potential.features.potential_pipeline.handlers.track_b.analyses_submit import (
    create_analyses_submit_router,
)
from potential.features.potential_pipeline.handlers.track_b.sub_card_buttons import (
    create_sub_card_buttons_track_b_router,
)
from potential.features.potential_pipeline.handlers.track_b.treatment_cancel_flow import (  # noqa: E501
    TreatmentCancelSG,
    create_treatment_cancel_flow_router,
)
from potential.features.potential_pipeline.handlers.track_b.treatment_prolong_flow import (  # noqa: E501
    TreatmentProlongSG,
    create_treatment_prolong_flow_router,
)
from potential.features.potential_pipeline.handlers.track_b.treatment_retake_picker import (  # noqa: E501
    create_treatment_retake_router,
)
from potential.features.potential_pipeline.handlers.track_b.verdict_ok import (
    create_verdict_ok_router,
)
from potential.features.potential_pipeline.handlers.track_b.verdict_rejected_flow import (  # noqa: E501
    VerdictRejectedSG,
    create_verdict_rejected_flow_router,
)
from potential.features.potential_pipeline.handlers.track_b.verdict_treatment_flow import (  # noqa: E501
    VerdictTreatmentSG,
    create_verdict_treatment_flow_router,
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

    # ===== S5 Track B: callback-only routers =====
    parent.include_router(create_sub_card_buttons_track_b_router())
    parent.include_router(create_analyses_submit_router())
    parent.include_router(create_verdict_ok_router())
    parent.include_router(create_analyses_picker_router())
    parent.include_router(create_analyses_reschedule_router())
    parent.include_router(create_treatment_retake_router())

    # ===== S5 Track B: text-input + compound flows -- need ContentFilter =====

    analyses_cancel_mw = ContentFilterMiddleware(
        default_msg=ContentFilterTemplates.use_menu_buttons(),
        rules={
            _state_key(AnalysesCancelSG.waiting_input): ContentRule(
                allowed=frozenset({"text"}),
                error_msg=ContentFilterTemplates.send_text(),
            ),
            _state_key(AnalysesCancelSG.waiting_manual): ContentRule(
                allowed=frozenset({"text"}),
                error_msg=ContentFilterTemplates.send_text(),
            ),
        },
    )
    analyses_cancel_router = create_analyses_cancel_flow_router()
    analyses_cancel_router.message.outer_middleware(analyses_cancel_mw)
    parent.include_router(analyses_cancel_router)

    verdict_treatment_mw = ContentFilterMiddleware(
        default_msg=ContentFilterTemplates.use_menu_buttons(),
        rules={
            _state_key(VerdictTreatmentSG.waiting_input): ContentRule(
                allowed=frozenset({"text"}),
                error_msg=ContentFilterTemplates.send_text(),
            ),
            _state_key(VerdictTreatmentSG.waiting_manual): ContentRule(
                allowed=frozenset({"text"}),
                error_msg=ContentFilterTemplates.send_text(),
            ),
        },
    )
    verdict_treatment_router = create_verdict_treatment_flow_router()
    verdict_treatment_router.message.outer_middleware(verdict_treatment_mw)
    parent.include_router(verdict_treatment_router)

    verdict_rejected_mw = ContentFilterMiddleware(
        default_msg=ContentFilterTemplates.use_menu_buttons(),
        rules={
            _state_key(VerdictRejectedSG.waiting_input): ContentRule(
                allowed=frozenset({"text"}),
                error_msg=ContentFilterTemplates.send_text(),
            ),
            _state_key(VerdictRejectedSG.waiting_manual): ContentRule(
                allowed=frozenset({"text"}),
                error_msg=ContentFilterTemplates.send_text(),
            ),
        },
    )
    verdict_rejected_router = create_verdict_rejected_flow_router()
    verdict_rejected_router.message.outer_middleware(verdict_rejected_mw)
    parent.include_router(verdict_rejected_router)

    treatment_prolong_mw = ContentFilterMiddleware(
        default_msg=ContentFilterTemplates.use_menu_buttons(),
        rules={
            _state_key(TreatmentProlongSG.waiting_input): ContentRule(
                allowed=frozenset({"text"}),
                error_msg=ContentFilterTemplates.send_text(),
            ),
            _state_key(TreatmentProlongSG.waiting_manual): ContentRule(
                allowed=frozenset({"text"}),
                error_msg=ContentFilterTemplates.send_text(),
            ),
        },
    )
    treatment_prolong_router = create_treatment_prolong_flow_router()
    treatment_prolong_router.message.outer_middleware(treatment_prolong_mw)
    parent.include_router(treatment_prolong_router)

    treatment_cancel_mw = ContentFilterMiddleware(
        default_msg=ContentFilterTemplates.use_menu_buttons(),
        rules={
            _state_key(TreatmentCancelSG.waiting_input): ContentRule(
                allowed=frozenset({"text"}),
                error_msg=ContentFilterTemplates.send_text(),
            ),
            _state_key(TreatmentCancelSG.waiting_manual): ContentRule(
                allowed=frozenset({"text"}),
                error_msg=ContentFilterTemplates.send_text(),
            ),
        },
    )
    treatment_cancel_router = create_treatment_cancel_flow_router()
    treatment_cancel_router.message.outer_middleware(treatment_cancel_mw)
    parent.include_router(treatment_cancel_router)
