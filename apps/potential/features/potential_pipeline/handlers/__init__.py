"""Potential pipeline handlers — register all sub-routers + content rules.

The global ContentFilterMiddleware (constructed in main.py::create_dp) is
passed to register_all, which registers a ContentRule per <text-input SG>
for `waiting_input` (text-only), `waiting_normalizing` (Bug 8 busy window —
blocks all) and `waiting_llm_review` (confirm card — blocks all).
22 SGs * 3 states = 66 registrations. PM-S9-1 (drift) is mitigated by
tests/libs/middleware/test_content_filter_drift.py.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery

from apps.potential.features.potential_pipeline.handlers.archive.archive_flow import (
    ArchiveFlowSG,
    create_archive_flow_router,
)
from apps.potential.features.potential_pipeline.handlers.callback.return_flow import (
    CallbackFlowSG,
    create_callback_flow_router,
)
from apps.potential.features.potential_pipeline.handlers.card import create_card_router
from apps.potential.features.potential_pipeline.handlers.filter_menu import (
    create_filter_menu_router,
)
from apps.potential.features.potential_pipeline.handlers.list import create_list_router
from apps.potential.features.potential_pipeline.handlers.search import (
    create_search_router,
)
from apps.potential.features.potential_pipeline.handlers.stale_flow_button import (
    create_stale_flow_button_router,
)
from apps.potential.features.potential_pipeline.handlers.track_a.coke_extend_flow import (  # noqa: E501
    CokeExtendSG,
    create_coke_extend_router,
)
from apps.potential.features.potential_pipeline.handlers.track_a.coke_finish_picker import (  # noqa: E501
    create_coke_finish_picker_router,
)
from apps.potential.features.potential_pipeline.handlers.track_a.coke_start_picker import (  # noqa: E501
    create_coke_start_router,
)
from apps.potential.features.potential_pipeline.handlers.track_a.coke_stop_flow import (
    CokeStopSG,
    create_coke_stop_router,
)
from apps.potential.features.potential_pipeline.handlers.track_a.period_cancel_flow import (  # noqa: E501
    PeriodCancelSG,
    create_period_cancel_router,
)
from apps.potential.features.potential_pipeline.handlers.track_a.period_reschedule_flow import (  # noqa: E501
    PeriodRescheduleSG,
    create_period_reschedule_router,
)
from apps.potential.features.potential_pipeline.handlers.track_a.period_started_picker import (  # noqa: E501
    create_period_started_picker_router,
)
from apps.potential.features.potential_pipeline.handlers.track_a.period_waiting_picker import (  # noqa: E501
    create_period_waiting_router,
)
from apps.potential.features.potential_pipeline.handlers.track_a.sub_card_buttons import (  # noqa: E501
    create_period_sub_card_router,
)
from apps.potential.features.potential_pipeline.handlers.track_b.analyses_cancel_flow import (  # noqa: E501
    AnalysesCancelSG,
    create_analyses_cancel_flow_router,
)
from apps.potential.features.potential_pipeline.handlers.track_b.analyses_reschedule_flow import (  # noqa: E501
    AnalysesRescheduleSG,
    create_analyses_reschedule_router,
)
from apps.potential.features.potential_pipeline.handlers.track_b.analyses_submit import (  # noqa: E501
    create_analyses_submit_router,
)
from apps.potential.features.potential_pipeline.handlers.track_b.doctor_1st_entry_picker import (  # noqa: E501
    create_doctor_1st_entry_picker_router,
)
from apps.potential.features.potential_pipeline.handlers.track_b.doctor_2nd_entry_picker import (  # noqa: E501
    create_doctor_2nd_entry_picker_router,
)
from apps.potential.features.potential_pipeline.handlers.track_b.doctor_reschedule_flow import (  # noqa: E501
    DOCTOR_1ST_RESCHEDULE_CONFIG,
    DOCTOR_2ND_RESCHEDULE_CONFIG,
    Doctor1stRescheduleSG,
    Doctor2ndRescheduleSG,
    create_doctor_reschedule_router,
)
from apps.potential.features.potential_pipeline.handlers.track_b.donor_verdict_ok import (  # noqa: E501
    create_donor_verdict_ok_router,
)
from apps.potential.features.potential_pipeline.handlers.track_b.donor_verdict_rejected_flow import (  # noqa: E501
    DonorVerdictRejectedSG,
    create_donor_verdict_rejected_flow_router,
)
from apps.potential.features.potential_pipeline.handlers.track_b.sub_card_buttons import (  # noqa: E501
    create_sub_card_buttons_track_b_router,
)
from apps.potential.features.potential_pipeline.handlers.track_b.producer_dialog import (  # noqa: E501
    create_producer_dialog_router,
)
from apps.potential.features.potential_pipeline.handlers.track_b.submenu_handler import (  # noqa: E501
    create_analyses_menu_router,
)
from apps.potential.features.potential_pipeline.handlers.track_b.treatment_cancel_flow import (  # noqa: E501
    TreatmentCancelSG,
    create_treatment_cancel_flow_router,
)
from apps.potential.features.potential_pipeline.handlers.track_b.treatment_done_picker import (  # noqa: E501
    create_treatment_done_router,
)
from apps.potential.features.potential_pipeline.handlers.track_b.treatment_prolong_flow import (  # noqa: E501
    TreatmentProlongSG,
    create_treatment_prolong_flow_router,
)
from apps.potential.features.potential_pipeline.handlers.track_b.verdict_ok import (
    create_verdict_ok_router,
)
from apps.potential.features.potential_pipeline.handlers.track_b.verdict_rejected_flow import (  # noqa: E501
    VerdictRejectedSG,
    create_verdict_rejected_flow_router,
)
from apps.potential.features.potential_pipeline.handlers.track_b.verdict_treatment_flow import (  # noqa: E501
    VerdictTreatmentSG,
    create_verdict_treatment_flow_router,
)
from apps.potential.features.potential_pipeline.handlers.track_c.other_cancel_flow import (  # noqa: E501
    create_other_cancel_flow_router,
)
from apps.potential.features.potential_pipeline.handlers.track_c.other_complete import (
    create_other_complete_router,
)
from apps.potential.features.potential_pipeline.handlers.track_c.other_reschedule_picker import (  # noqa: E501
    OtherRescheduleSG,
    create_other_reschedule_router,
)
from apps.potential.features.potential_pipeline.handlers.track_c.other_text_flow import (  # noqa: E501
    create_other_text_flow_router,
)
from apps.potential.features.potential_pipeline.handlers.track_c.states import (
    OtherCancelSG,
    OtherFlowSG,
)
from apps.potential.features.potential_pipeline.handlers.track_c.sub_card_buttons import (  # noqa: E501
    create_sub_card_buttons_track_c_router,
)
from apps.potential.features.potential_pipeline.handlers.track_d.dif_entry_picker import (  # noqa: E501
    create_dif_entry_router,
)
from apps.potential.features.potential_pipeline.handlers.track_d.dif_ok_picker import (
    create_dif_ok_router,
)
from apps.potential.features.potential_pipeline.handlers.track_d.dif_reschedule_flow import (  # noqa: E501
    create_dif_reschedule_router,
)
from apps.potential.features.potential_pipeline.handlers.track_d.dif_skip_flow import (
    create_dif_skip_router,
)
from apps.potential.features.potential_pipeline.handlers.track_d.flight_entry_picker import (  # noqa: E501
    create_flight_entry_router,
)
from apps.potential.features.potential_pipeline.handlers.track_d.flight_reschedule_flow import (  # noqa: E501
    create_flight_reschedule_router,
)
from apps.potential.features.potential_pipeline.handlers.track_d.fly_ok_picker import (
    create_fly_ok_router,
)
from apps.potential.features.potential_pipeline.handlers.track_d.not_flown_flow import (
    create_not_flown_router,
)
from apps.potential.features.potential_pipeline.handlers.track_d.states import (
    DifRescheduleSG,
    DifSkipSG,
    FlightRescheduleSG,
    NotFlownSG,
)
from apps.potential.features.potential_pipeline.handlers.track_d.sub_card_buttons import (  # noqa: E501
    create_track_d_sub_card_router,
)
from apps.potential.features.potential_pipeline.handlers.transfer_flow import (
    create_transfer_router,
)
from apps.potential.features.potential_pipeline.states import SearchSG
from apps.potential.flows.text_input_cli import handle_edit_callback
from apps.potential.middleware.normalizer_kill import NormalizerKillMiddleware
from apps.potential.providers.normalizer import (
    NormalizerProcessManager,
    TreatmentNormalizerProcessManager,
)
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.middleware.dialog.content_filter import ContentRule
from libs.templates.content_filter import ContentFilterTemplates

if TYPE_CHECKING:
    from libs.middleware import ContentFilterMiddleware


# 22 text-input SGs (waiting_input + waiting_normalizing + waiting_llm_review each).
# Also: SearchSG, 12 calendar pickers, NormalizerLockSG.
_TEXT_INPUT_GROUPS: tuple[type[StatesGroup], ...] = (
    PeriodCancelSG,
    PeriodRescheduleSG,
    CokeExtendSG,
    CokeStopSG,
    AnalysesCancelSG,
    AnalysesRescheduleSG,
    VerdictTreatmentSG,
    VerdictRejectedSG,
    TreatmentProlongSG,
    TreatmentCancelSG,
    DonorVerdictRejectedSG,
    Doctor1stRescheduleSG,
    Doctor2ndRescheduleSG,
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
    """Register ContentRules for the waiting_input/normalizing/llm_review states.

    Bug 8: the busy window (waiting_normalizing, model streaming) blocks all
    content with «дождитесь ответа модели»; the confirm card (waiting_llm_review,
    ✅/✏️/◀ buttons) blocks typed text with «используйте кнопки меню».
    """
    text_rule = ContentRule(
        allowed=frozenset({"text"}),
        error_msg=ContentFilterTemplates.send_text,
    )
    busy_rule = ContentRule(
        allowed=frozenset(),
        error_msg=ContentFilterTemplates.translation_in_progress,
    )
    review_rule = ContentRule(
        allowed=frozenset(),
        error_msg=ContentFilterTemplates.use_menu_buttons,
    )
    for sg in _TEXT_INPUT_GROUPS:
        content_mw.register(_state_key(sg.waiting_input), text_rule)  # type: ignore[attr-defined]
        norm_state = getattr(sg, "waiting_normalizing", None)
        if norm_state is not None:
            content_mw.register(_state_key(norm_state), busy_rule)
        review_state = getattr(sg, "waiting_llm_review", None)
        if review_state is not None:
            content_mw.register(_state_key(review_state), review_rule)
    content_mw.register(_state_key(SearchSG.waiting_query), text_rule)

    from apps.potential.flows.text_input_cli import NormalizerLockSG

    # Post-confirm Uzbek-translation busy window — keeps «дождитесь ответа».
    content_mw.register(
        _state_key(NormalizerLockSG.waiting_translation),
        busy_rule,
    )

    # 1c C8: the brain dialog accepts text + passport photo/scan while open;
    # both model windows (streaming + post-✅ commit) stay content-blocked.
    from libs.flows.brain_dialog import BrainDialogSG
    from libs.templates.flows import FlowPrompts

    content_mw.register(
        _state_key(BrainDialogSG.in_dialog),
        ContentRule(
            allowed=frozenset({"text", "photo", "document"}),
            error_msg=FlowPrompts.brain_send_file_or_text,
        ),
    )
    content_mw.register(_state_key(BrainDialogSG.normalizing), busy_rule)
    content_mw.register(_state_key(BrainDialogSG.committing), busy_rule)


def register_all(
    parent: Router, content_mw: ContentFilterMiddleware | None = None
) -> None:
    """Include all sub-routers on the parent `potential_pipeline` router.

    When content_mw is provided, register all text-input
    ContentRule pairs. Sub-routers themselves carry no
    middleware -- the global instance handles content filtering for every
    Message event regardless of which router would have matched it.
    """
    if content_mw is not None:
        _register_text_states(content_mw)

    parent.callback_query.middleware(
        NormalizerKillMiddleware(
            (NormalizerProcessManager, TreatmentNormalizerProcessManager)
        )
    )

    @parent.callback_query(FlowStepCb.filter(F.step == FlowStepAction.EDIT))
    async def on_edit(cb: CallbackQuery, state: FSMContext) -> None:
        # 1c: in the brain dialog typed input is ALREADY open — ✏️ only strips
        # the buttons (design C19); the normalizer review flow keeps its
        # review→input transition below.
        from libs.flows.brain_dialog import BrainDialogSG

        current = await state.get_state()
        if current == BrainDialogSG.in_dialog.state:
            if cb.message is not None and cb.bot is not None:
                import contextlib

                from aiogram.exceptions import TelegramBadRequest

                with contextlib.suppress(TelegramBadRequest):
                    await cb.bot.edit_message_reply_markup(
                        chat_id=cb.from_user.id,
                        message_id=cb.message.message_id,
                        reply_markup=None,
                    )
            return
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
    parent.include_router(create_producer_dialog_router())  # 1c brain dialog
    parent.include_router(create_analyses_reschedule_router())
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
    parent.include_router(create_doctor_reschedule_router(DOCTOR_1ST_RESCHEDULE_CONFIG))
    parent.include_router(create_doctor_reschedule_router(DOCTOR_2ND_RESCHEDULE_CONFIG))

    # Archive
    parent.include_router(create_archive_flow_router())

    # Callback (return-to-queue)
    parent.include_router(create_callback_flow_router())

    # Track C
    parent.include_router(create_sub_card_buttons_track_c_router())
    parent.include_router(create_other_complete_router())
    parent.include_router(create_other_reschedule_router())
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

    # Stale flow-step catch-all — MUST remain the LAST include_router: aiogram
    # tries sub-routers in include order; every live CANCEL/CONFIRM handler is
    # state-filtered (handlers.md §34 pattern, BOTH drift-locked by
    # test_cancel_handlers_have_state_filter.py), so only orphaned `fls:`
    # clicks reach it (include-order drift-locked by test_stale_flow_button.py).
    parent.include_router(create_stale_flow_button_router())
