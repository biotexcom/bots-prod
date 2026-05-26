"""Potential pipeline handlers — register all sub-routers + content rules.

The global ContentFilterMiddleware (constructed in main.py::create_dp) is
passed to register_all and gets ContentRule({"text"}, send_text)
registrations per <text-input SG> pair for both `waiting_input` and
`waiting_llm_review` states. 21 SGs * 2 states = 42 registrations.
PM-S9-1 (drift) is mitigated by
tests/libs/middleware/test_content_filter_drift.py.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery

from libs.flows.text_input_cli import handle_edit_callback
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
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
from potential.features.potential_pipeline.handlers.list import create_list_router
from potential.features.potential_pipeline.handlers.search import (
    create_search_router,
)
from potential.features.potential_pipeline.handlers.track_a.coke_extend_flow import (
    CokeExtendSG,
    create_coke_extend_router,
)
from potential.features.potential_pipeline.handlers.track_a.coke_finish_picker import (
    CokeFinishSG,
    create_coke_finish_picker_router,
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
from potential.features.potential_pipeline.handlers.track_a.period_reschedule_flow import (  # noqa: E501
    PeriodRescheduleSG,
    create_period_reschedule_router,
)
from potential.features.potential_pipeline.handlers.track_a.period_started_picker import (  # noqa: E501
    PeriodStartedPickerSG,
    create_period_started_picker_router,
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
from potential.features.potential_pipeline.handlers.track_b.analyses_reschedule_flow import (  # noqa: E501
    AnalysesRescheduleSG,
    create_analyses_reschedule_router,
)
from potential.features.potential_pipeline.handlers.track_b.analyses_result_reschedule_flow import (  # noqa: E501
    AnalysesResultRescheduleSG,
    create_analyses_result_reschedule_router,
)
from potential.features.potential_pipeline.handlers.track_b.analyses_submit import (
    AnalysesSubmitSG,
    create_analyses_submit_router,
)
from potential.features.potential_pipeline.handlers.track_b.doctor_1st_entry_picker import (  # noqa: E501
    Doctor1stEntryPickerSG,
    create_doctor_1st_entry_picker_router,
)
from potential.features.potential_pipeline.handlers.track_b.doctor_2nd_entry_picker import (  # noqa: E501
    Doctor2ndEntryPickerSG,
    create_doctor_2nd_entry_picker_router,
)
from potential.features.potential_pipeline.handlers.track_b.donor_verdict_ok import (
    create_donor_verdict_ok_router,
)
from potential.features.potential_pipeline.handlers.track_b.donor_verdict_rejected_flow import (  # noqa: E501
    DonorVerdictRejectedSG,
    create_donor_verdict_rejected_flow_router,
)
from potential.features.potential_pipeline.handlers.track_b.program_choice import (
    create_program_choice_router,
)
from potential.features.potential_pipeline.handlers.track_b.sub_card_buttons import (
    create_sub_card_buttons_track_b_router,
)
from potential.features.potential_pipeline.handlers.track_b.submenu_handler import (
    create_analyses_menu_router,
)
from potential.features.potential_pipeline.handlers.track_b.treatment_cancel_flow import (  # noqa: E501
    TreatmentCancelSG,
    create_treatment_cancel_flow_router,
)
from potential.features.potential_pipeline.handlers.track_b.treatment_done_picker import (  # noqa: E501
    create_treatment_done_router,
)
from potential.features.potential_pipeline.handlers.track_b.treatment_prolong_flow import (  # noqa: E501
    TreatmentProlongSG,
    create_treatment_prolong_flow_router,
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
    OtherRescheduleSG,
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
from potential.features.potential_pipeline.handlers.track_d.dif_entry_picker import (
    create_dif_entry_router,
)
from potential.features.potential_pipeline.handlers.track_d.dif_ok_picker import (
    create_dif_ok_router,
)
from potential.features.potential_pipeline.handlers.track_d.dif_reschedule_flow import (
    create_dif_reschedule_router,
)
from potential.features.potential_pipeline.handlers.track_d.dif_skip_flow import (
    create_dif_skip_router,
)
from potential.features.potential_pipeline.handlers.track_d.flight_entry_picker import (
    create_flight_entry_router,
)
from potential.features.potential_pipeline.handlers.track_d.flight_reschedule_flow import (  # noqa: E501
    create_flight_reschedule_router,
)
from potential.features.potential_pipeline.handlers.track_d.fly_ok_picker import (
    create_fly_ok_router,
)
from potential.features.potential_pipeline.handlers.track_d.not_flown_flow import (
    create_not_flown_router,
)
from potential.features.potential_pipeline.handlers.track_d.states import (
    DifEntrySG,
    DifRescheduleSG,
    DifSkipSG,
    FlightEntrySG,
    FlightRescheduleSG,
    NotFlownSG,
)
from potential.features.potential_pipeline.handlers.track_d.sub_card_buttons import (
    create_track_d_sub_card_router,
)
from potential.features.potential_pipeline.handlers.transfer_flow import (
    create_transfer_router,
)
from potential.features.potential_pipeline.states import SearchSG

if TYPE_CHECKING:
    from libs.middleware import ContentFilterMiddleware


# 21 text-input SGs (waiting_input + waiting_llm_review each).
# Also: SearchSG, 12 calendar pickers, NormalizerLockSG.
_TEXT_INPUT_GROUPS: tuple[type[StatesGroup], ...] = (
    PeriodCancelSG,
    PeriodRescheduleSG,
    CokeExtendSG,
    CokeStopSG,
    AnalysesCancelSG,
    AnalysesRescheduleSG,
    AnalysesResultRescheduleSG,
    VerdictTreatmentSG,
    VerdictRejectedSG,
    TreatmentProlongSG,
    TreatmentCancelSG,
    DonorVerdictRejectedSG,
    ArchiveFlowSG,
    CallbackFlowSG,
    OtherFlowSG,
    OtherCancelSG,
    OtherRescheduleSG,
    # S16c Track D:
    DifSkipSG,
    NotFlownSG,
    DifRescheduleSG,
    FlightRescheduleSG,
)


def _state_key(state_obj: object) -> str:
    """Assert-and-narrow State.state (aiogram typed as str | None)."""
    assert isinstance(state_obj, State)
    assert state_obj.state is not None
    return state_obj.state


def _register_text_states(content_mw: ContentFilterMiddleware) -> None:
    """Register ContentRules for waiting_input + waiting_llm_review."""
    text_rule = ContentRule(
        allowed=frozenset({"text"}),
        error_msg=ContentFilterTemplates.send_text(),
    )
    block_rule = ContentRule(
        allowed=frozenset(),
        error_msg=ContentFilterTemplates.translation_in_progress(),
    )
    for sg in _TEXT_INPUT_GROUPS:
        content_mw.register(_state_key(sg.waiting_input), text_rule)  # type: ignore[attr-defined]
        review_state = getattr(sg, "waiting_llm_review", None)
        if review_state is not None:
            content_mw.register(_state_key(review_state), block_rule)
    content_mw.register(_state_key(SearchSG.waiting_query), text_rule)
    calendar_rule = ContentRule(
        allowed=frozenset(),
        error_msg=ContentFilterTemplates.use_menu_buttons(),
    )
    content_mw.register(_state_key(CokeFinishSG.waiting_date), calendar_rule)
    content_mw.register(_state_key(PeriodStartedPickerSG.waiting_date), calendar_rule)
    content_mw.register(_state_key(OtherCancelSG.waiting_cancel_date), calendar_rule)
    content_mw.register(_state_key(DifSkipSG.waiting_skip_date), calendar_rule)
    content_mw.register(_state_key(PeriodCancelSG.waiting_cancel_date), calendar_rule)
    content_mw.register(_state_key(DifEntrySG.waiting_date), calendar_rule)
    content_mw.register(_state_key(FlightEntrySG.waiting_date), calendar_rule)
    content_mw.register(_state_key(NotFlownSG.waiting_not_flown_date), calendar_rule)
    content_mw.register(_state_key(Doctor1stEntryPickerSG.waiting_date), calendar_rule)
    content_mw.register(_state_key(Doctor2ndEntryPickerSG.waiting_date), calendar_rule)
    content_mw.register(_state_key(VerdictRejectedSG.waiting_date), calendar_rule)
    content_mw.register(_state_key(AnalysesSubmitSG.waiting_date), calendar_rule)

    from libs.flows.text_input_cli import NormalizerLockSG

    translation_rule = ContentRule(
        allowed=frozenset(),
        error_msg=ContentFilterTemplates.translation_in_progress(),
    )
    content_mw.register(
        _state_key(NormalizerLockSG.waiting_translation),
        translation_rule,
    )


def register_all(
    parent: Router, content_mw: ContentFilterMiddleware | None = None
) -> None:
    """Include all sub-routers on the parent `potential_pipeline` router.

    When content_mw is provided, register all text + calendar
    ContentRule pairs. Sub-routers themselves carry no
    middleware -- the global instance handles content filtering for every
    Message event regardless of which router would have matched it.
    """
    if content_mw is not None:
        _register_text_states(content_mw)

    @parent.callback_query(FlowStepCb.filter(F.step == FlowStepAction.EDIT))
    async def on_edit(cb: CallbackQuery, state: FSMContext) -> None:
        await handle_edit_callback(cb, state)

    parent.include_router(create_list_router())
    parent.include_router(create_transfer_router())
    parent.include_router(create_card_router())
    parent.include_router(create_filter_menu_router())
    parent.include_router(create_search_router())

    # Track A
    parent.include_router(create_period_started_picker_router())
    parent.include_router(create_period_sub_card_router())
    parent.include_router(create_coke_start_router())
    parent.include_router(create_period_reschedule_router())
    parent.include_router(create_period_waiting_router())
    parent.include_router(create_period_cancel_router())
    parent.include_router(create_coke_extend_router())
    parent.include_router(create_coke_stop_router())
    parent.include_router(create_coke_finish_picker_router())

    # Track B
    parent.include_router(create_analyses_menu_router())  # S32 submenu BACK
    parent.include_router(create_sub_card_buttons_track_b_router())
    parent.include_router(create_analyses_submit_router())
    parent.include_router(create_verdict_ok_router())
    parent.include_router(create_donor_verdict_ok_router())
    parent.include_router(create_donor_verdict_rejected_flow_router())
    parent.include_router(create_program_choice_router())  # S15b
    parent.include_router(create_analyses_picker_router())
    parent.include_router(create_analyses_reschedule_router())
    parent.include_router(create_analyses_result_reschedule_router())
    parent.include_router(create_treatment_done_router())
    parent.include_router(create_analyses_cancel_flow_router())
    parent.include_router(create_verdict_treatment_flow_router())
    parent.include_router(create_verdict_rejected_flow_router())
    # S14 Task 8.3 reverted S13 sub-scope C: `[📅 Продлить]` is now always a
    # compound LLM+DatePicker flow (Rule 12). The 2-button choice screen has
    # been deleted; the prolong_flow_router catches `TrackBSub.TREATMENT_PROLONG`
    # directly via its TextInputLLMConfig.entry_filter.
    parent.include_router(create_treatment_prolong_flow_router())
    parent.include_router(create_treatment_cancel_flow_router())
    parent.include_router(create_doctor_1st_entry_picker_router())
    parent.include_router(create_doctor_2nd_entry_picker_router())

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

    # Track D
    parent.include_router(create_track_d_sub_card_router())
    parent.include_router(create_dif_entry_router())
    parent.include_router(create_flight_entry_router())
    parent.include_router(create_dif_ok_router())
    parent.include_router(create_fly_ok_router())
    parent.include_router(create_dif_skip_router())
    parent.include_router(create_not_flown_router())
    parent.include_router(create_dif_reschedule_router())
    parent.include_router(create_flight_reschedule_router())
