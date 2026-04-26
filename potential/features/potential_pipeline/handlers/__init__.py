"""Potential pipeline handlers — register all sub-routers on the parent."""

from aiogram import Router

from libs.middleware import ContentFilterMiddleware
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
)
from potential.features.potential_pipeline.handlers.track_c.sub_card_buttons import (
    create_sub_card_buttons_track_c_router,
)


def _state_key(state_obj: object) -> str:
    """Assert-and-narrow State.state (aiogram typed as str | None)."""
    from aiogram.fsm.state import State

    assert isinstance(state_obj, State)
    assert state_obj.state is not None
    return state_obj.state


def _text_only_content_filter(*states: object) -> ContentFilterMiddleware:
    """ContentFilterMiddleware that allows only `text` in the given FSM states.

    Non-listed states use the soft `use_menu_buttons` fallback. Used by every
    text-input flow router so stray photos/stickers in waiting_* states get a
    "send text" reply instead of falling through to the handler.
    """
    text_rule = ContentRule(
        allowed=frozenset({"text"}),
        error_msg=ContentFilterTemplates.send_text(),
    )
    return ContentFilterMiddleware(
        default_msg=ContentFilterTemplates.use_menu_buttons(),
        rules={_state_key(s): text_rule for s in states},
    )


def _attach_text_flow(parent: Router, router: Router, *states: object) -> None:
    """Attach text-only ContentFilterMiddleware to `router`, include on `parent`."""
    router.message.outer_middleware(_text_only_content_filter(*states))
    parent.include_router(router)


def register_all(parent: Router) -> None:
    """Include all sub-routers on the parent `potential_pipeline` router.

    S5c removed the F.text-based tab_switch_to_potential router — the
    inline-tab callback is handled by the trainee feature router (single
    handler routes both targets via TabSwitch.filter()).
    """
    parent.include_router(create_list_router())
    parent.include_router(create_card_router())
    parent.include_router(create_filter_menu_router())

    # S4 Track A: 3 DatePicker routers + 1 sub-card buttons — callback-only.
    parent.include_router(create_period_sub_card_router())
    parent.include_router(create_coke_start_router())
    parent.include_router(create_period_reschedule_router())
    parent.include_router(create_period_waiting_router())

    # Text-input flow routers -- ContentFilterMiddleware blocks stray
    # photos/stickers in waiting_input/waiting_manual states with a "send text"
    # reply; other states use the soft menu-buttons fallback.

    # Track A
    _attach_text_flow(
        parent,
        create_period_cancel_router(),
        PeriodCancelSG.waiting_input,
        PeriodCancelSG.waiting_manual,
    )
    _attach_text_flow(
        parent,
        create_coke_stop_router(),
        CokeStopSG.waiting_input,
        CokeStopSG.waiting_manual,
    )

    # Track B -- callback-only routers (no ContentFilter needed)
    parent.include_router(create_sub_card_buttons_track_b_router())
    parent.include_router(create_analyses_submit_router())
    parent.include_router(create_verdict_ok_router())
    parent.include_router(create_analyses_picker_router())
    parent.include_router(create_analyses_reschedule_router())
    parent.include_router(create_treatment_retake_router())

    # Track B -- text-input + compound flows
    _attach_text_flow(
        parent,
        create_analyses_cancel_flow_router(),
        AnalysesCancelSG.waiting_input,
        AnalysesCancelSG.waiting_manual,
    )
    _attach_text_flow(
        parent,
        create_verdict_treatment_flow_router(),
        VerdictTreatmentSG.waiting_input,
        VerdictTreatmentSG.waiting_manual,
    )
    _attach_text_flow(
        parent,
        create_verdict_rejected_flow_router(),
        VerdictRejectedSG.waiting_input,
        VerdictRejectedSG.waiting_manual,
    )
    _attach_text_flow(
        parent,
        create_treatment_prolong_flow_router(),
        TreatmentProlongSG.waiting_input,
        TreatmentProlongSG.waiting_manual,
    )
    _attach_text_flow(
        parent,
        create_treatment_cancel_flow_router(),
        TreatmentCancelSG.waiting_input,
        TreatmentCancelSG.waiting_manual,
    )

    # Finale (Phase S6 Phase 6) -- callback-only routers for the [✅ Попала] +
    # [◀ Назад] buttons. Joined router writes the terminal event in a single
    # transaction; back router re-renders the main card.
    parent.include_router(create_finale_joined_router())
    parent.include_router(create_finale_back_router())

    # Finale (Phase S6 Phase 7) -- text-input flow for [🏁❌ Не попала в программу].
    _attach_text_flow(
        parent,
        create_finale_not_joined_router(),
        FinaleNotJoinedSG.waiting_input,
        FinaleNotJoinedSG.waiting_manual,
    )

    # Archive (Phase S6 Phase 8) -- preconfirm + nested text-input flow for
    # [🗑 В архив]. The manual fallback path uses the inner text_input states;
    # only those need ContentFilterMiddleware to block stray photos/stickers.
    _attach_text_flow(
        parent,
        create_archive_flow_router(),
        ArchiveFlowSG.waiting_input,
        ArchiveFlowSG.waiting_manual,
    )

    # Callback flow (Phase S6 Phase 9) -- preconfirm + nested text-input flow
    # for [↩️ В обзвон]. Same pattern as archive: only the inner text_input
    # states need ContentFilterMiddleware.
    _attach_text_flow(
        parent,
        create_callback_flow_router(),
        CallbackFlowSG.waiting_input,
        CallbackFlowSG.waiting_manual,
    )

    # Track C ("Другое") -- Phase S6 Phase 3 + 4. Compound entry flow
    # (text + LLM + calendar) -- stage 1 needs ContentFilter for the inner
    # text_input states; stage 2 (calendar) is callback-only. Sub-card
    # back / done / reschedule are callback-only. Cancel is text-input.
    parent.include_router(create_sub_card_buttons_track_c_router())
    parent.include_router(create_other_complete_router())
    parent.include_router(create_other_reschedule_router())
    parent.include_router(create_other_end_date_picker_router())

    # Compound 2-stage flow text-input portion (uses OtherFlowSG.waiting_input
    # / waiting_manual states for the LLM step).
    from potential.features.potential_pipeline.handlers.track_c.states import (
        OtherFlowSG,
    )

    _attach_text_flow(
        parent,
        create_other_text_flow_router(),
        OtherFlowSG.waiting_input,
        OtherFlowSG.waiting_manual,
    )

    # Cancel-reason text-input flow.
    _attach_text_flow(
        parent,
        create_other_cancel_flow_router(),
        OtherCancelSG.waiting_input,
        OtherCancelSG.waiting_manual,
    )
