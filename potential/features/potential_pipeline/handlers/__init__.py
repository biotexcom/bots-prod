"""Potential pipeline handlers — register all sub-routers + content rules.

Phase S9: removed _text_only_content_filter() + _attach_text_flow() helpers.
The global ContentFilterMiddleware (constructed in main.py::create_dp) is
passed to register_all and gets one ContentRule({"text"}, send_text)
registration per <text-input SG, waiting_input | waiting_manual> pair.
Total: 12 SGs * 2 states = 24 registrations. PM-S9-1 (drift) is mitigated
by tests/libs/middleware/test_content_filter_drift.py.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiogram import Router
from aiogram.fsm.state import State, StatesGroup

from libs.middleware.dialog.content_filter import ContentRule
from libs.templates.content_filter import ContentFilterTemplates
from potential.features.potential_pipeline.handlers.archive.archive_flow import (
    ArchiveFlowSG,
    create_archive_flow_router,
)
from potential.features.potential_pipeline.handlers.callback.return_flow import (
    CallbackFlowSG,
    create_callback_flow_router,
)
from potential.features.potential_pipeline.handlers.card import create_card_router
from potential.features.potential_pipeline.handlers.filter_menu import (
    create_filter_menu_router,
)
from potential.features.potential_pipeline.handlers.finale.dispatcher import (
    create_finale_back_router,
)
from potential.features.potential_pipeline.handlers.finale.joined_handler import (
    create_finale_joined_router,
)
from potential.features.potential_pipeline.handlers.finale.not_joined_flow import (
    FinaleNotJoinedSG,
    create_finale_not_joined_router,
)
from potential.features.potential_pipeline.handlers.list import create_list_router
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
from potential.features.potential_pipeline.handlers.track_b.treatment_prolong_choice import (  # noqa: E501
    create_treatment_prolong_choice_router,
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
from potential.features.potential_pipeline.handlers.track_c.other_cancel_flow import (
    create_other_cancel_flow_router,
)
from potential.features.potential_pipeline.handlers.track_c.other_complete import (
    create_other_complete_router,
)
from potential.features.potential_pipeline.handlers.track_c.other_end_date_picker import (  # noqa: E501
    create_other_end_date_picker_router,
)
from potential.features.potential_pipeline.handlers.track_c.other_reschedule_picker import (  # noqa: E501
    create_other_reschedule_router,
)
from potential.features.potential_pipeline.handlers.track_c.other_text_flow import (
    create_other_text_flow_router,
)
from potential.features.potential_pipeline.handlers.track_c.states import (
    OtherCancelSG,
    OtherFlowSG,
)
from potential.features.potential_pipeline.handlers.track_c.sub_card_buttons import (
    create_sub_card_buttons_track_c_router,
)

if TYPE_CHECKING:
    from libs.middleware import ContentFilterMiddleware


# 12 text-input StatesGroups -- each contributes 2 registrations
# (waiting_input + waiting_manual). Total: 24.
_TEXT_INPUT_GROUPS: tuple[type[StatesGroup], ...] = (
    PeriodCancelSG,
    CokeStopSG,
    AnalysesCancelSG,
    VerdictTreatmentSG,
    VerdictRejectedSG,
    TreatmentProlongSG,
    TreatmentCancelSG,
    FinaleNotJoinedSG,
    ArchiveFlowSG,
    CallbackFlowSG,
    OtherFlowSG,
    OtherCancelSG,
)


def _state_key(state_obj: object) -> str:
    """Assert-and-narrow State.state (aiogram typed as str | None)."""
    assert isinstance(state_obj, State)
    assert state_obj.state is not None
    return state_obj.state


def _register_text_states(content_mw: ContentFilterMiddleware) -> None:
    """Register one ContentRule({"text"}, send_text) per waiting_input/manual state.

    Idempotent on re-register (test reuse). Raises ValueError on conflict.

    Uses getattr because Pyright doesn't statically see the State attributes
    on type[StatesGroup] (they're class-defined in subclasses); each SG in
    _TEXT_INPUT_GROUPS is enforced to have these attrs by convention + the
    drift-lock test in tests/libs/middleware/test_content_filter_drift.py.
    """
    text_rule = ContentRule(
        allowed=frozenset({"text"}),
        error_msg=ContentFilterTemplates.send_text(),
    )
    # Phase S12 — only `waiting_input` per consumer (was: `waiting_input` +
    # `waiting_manual` × 12). The confirm/manual states were removed with the
    # one-step save FSM collapse.
    for sg in _TEXT_INPUT_GROUPS:
        content_mw.register(_state_key(sg.waiting_input), text_rule)  # type: ignore[attr-defined]


def register_all(
    parent: Router, content_mw: ContentFilterMiddleware | None = None
) -> None:
    """Include all sub-routers on the parent `potential_pipeline` router.

    Phase S9: when content_mw is provided, register all 24 <text-input state,
    ContentRule({"text"}, send_text)> pairs. Sub-routers themselves carry no
    middleware -- the global instance handles content filtering for every
    Message event regardless of which router would have matched it.
    """
    if content_mw is not None:
        _register_text_states(content_mw)

    parent.include_router(create_list_router())
    parent.include_router(create_card_router())
    parent.include_router(create_filter_menu_router())

    # Track A
    parent.include_router(create_period_sub_card_router())
    parent.include_router(create_coke_start_router())
    parent.include_router(create_period_reschedule_router())
    parent.include_router(create_period_waiting_router())
    parent.include_router(create_period_cancel_router())
    parent.include_router(create_coke_stop_router())

    # Track B
    parent.include_router(create_sub_card_buttons_track_b_router())
    parent.include_router(create_analyses_submit_router())
    parent.include_router(create_verdict_ok_router())
    parent.include_router(create_analyses_picker_router())
    parent.include_router(create_analyses_reschedule_router())
    parent.include_router(create_treatment_retake_router())
    parent.include_router(create_analyses_cancel_flow_router())
    parent.include_router(create_verdict_treatment_flow_router())
    parent.include_router(create_verdict_rejected_flow_router())
    # S13 sub-scope C — choice screen registers BEFORE the existing flow so
    # the [📅 Продлить] callback hits the choice screen first; clarify path
    # then transitions FSM into TreatmentProlongSG.waiting_input which the
    # existing prolong_flow_router handles.
    parent.include_router(create_treatment_prolong_choice_router())
    parent.include_router(create_treatment_prolong_flow_router())
    parent.include_router(create_treatment_cancel_flow_router())

    # Finale
    parent.include_router(create_finale_joined_router())
    parent.include_router(create_finale_back_router())
    parent.include_router(create_finale_not_joined_router())

    # Archive
    parent.include_router(create_archive_flow_router())

    # Callback (return-to-queue)
    parent.include_router(create_callback_flow_router())

    # Track C
    parent.include_router(create_sub_card_buttons_track_c_router())
    parent.include_router(create_other_complete_router())
    parent.include_router(create_other_reschedule_router())
    parent.include_router(create_other_end_date_picker_router())
    parent.include_router(create_other_text_flow_router())
    parent.include_router(create_other_cancel_flow_router())
