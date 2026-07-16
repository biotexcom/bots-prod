"""ф6 T12 (GRILL-9) — the conveyor cure-first treatment entry: the pending-step
picker helper, the 🤒 entry branch (flow instead of popup), the FSM seed, the
conveyor stage-2 SAVE, and the stamped ACTION_SCHEDULED closing the fold loop."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import Chat, Message

from apps.potential.features.potential_pipeline.handlers.track_b.submenu_handler import (  # noqa: E501
    _first_pending_treatment_step,
    create_analyses_menu_router,
)
from apps.potential.features.potential_pipeline.handlers.track_b.verdict_treatment_flow import (  # noqa: E501
    VerdictTreatmentSG,
    create_verdict_treatment_flow_router,
    enter_conveyor_treatment,
)
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, TrackBStageKind
from apps.potential.services.track_state.compute_treatment import compute_treatment
from apps.potential.services.track_state.verdict_plan import (
    PlanStep,
    VerdictPlanState,
    compute_verdict_plan,
)

_FLOW_MODULE = "apps.potential.features.potential_pipeline.handlers.track_b.verdict_treatment_flow"  # noqa: E501

_TODAY = date(2026, 7, 15)


def _step(order: int, kind: str, *, vid: int = 3) -> PlanStep:
    return PlanStep(
        order=order, step=kind, text_ru=f"шаг {order}", text_uz="",  # type: ignore[arg-type]
        closing=False, doctor="doctor_1st", verdict_event_id=vid,
        started=False, done=False,
    )


def _ev(eid: int, etype: str, payload: dict[str, Any]) -> CandidateEvent:
    return CandidateEvent(
        id=eid, contact_id=1, event_type=EventType(etype), payload=payload,
        created_at=datetime(2026, 7, 15, tzinfo=UTC), created_by=None,
    )


def test_first_pending_treatment_step_picks_the_treatment_step() -> None:
    plan = VerdictPlanState(steps=(_step(1, "analyses"), _step(2, "treatment")))
    step = _first_pending_treatment_step(plan)
    assert step is not None and step.order == 2


def test_first_pending_treatment_step_none_when_no_treatment() -> None:
    plan = VerdictPlanState(steps=(_step(1, "analyses"),))
    assert _first_pending_treatment_step(plan) is None


def test_first_pending_treatment_step_none_for_empty_plan() -> None:
    assert _first_pending_treatment_step(VerdictPlanState()) is None


def test_conveyor_action_scheduled_activates_treatment_and_marks_step() -> None:
    """The stamped ACTION_SCHEDULED (no ANALYSIS_RESULT pair) both activates the
    treatment fold AND marks the doctor plan step started."""
    events = [
        _ev(1, "doctor_verdict", {"duty": "surrogate_verdict", "kind": "cure_first",
            "plan": [{"order": 1, "step": "treatment", "text_ru": "железо",
                      "text_uz": "", "closing": False}]}),
        _ev(2, "action_scheduled", {"kind": "treatment", "end_date": "2026-08-01",
            "verdict_event_id": 1, "plan_step": 1, "full_ru": "железо"}),
    ]
    treatment = compute_treatment(events, now=_TODAY)
    assert treatment.kind is TrackBStageKind.ACTIVE
    plan = compute_verdict_plan(events)
    assert plan.steps[0].started is True
    assert plan.remaining() == ()  # the pending 🤒 step left the hint


def _handler(router: Any, name: str) -> Any:
    for h in router.callback_query.handlers:
        orig = getattr(h.callback, "__dishka_orig_func__", None)
        if orig is not None and orig.__name__ == name:
            return orig
    raise AssertionError(f"handler {name} not found")


async def _fsm() -> FSMContext:
    storage = MemoryStorage()
    key = StorageKey(bot_id=1, chat_id=99, user_id=99, thread_id=0)
    return FSMContext(storage=storage, key=key)


def _card(plan: VerdictPlanState) -> MagicMock:
    card = MagicMock()
    card.treatment.kind = TrackBStageKind.EMPTY
    card.verdict_plan = plan
    return card


async def _click_treatment(card: MagicMock) -> tuple[AsyncMock, MagicMock]:
    """Drive the 🤒 submenu click; return (enter_conveyor mock, callback_answer)."""
    handler = _handler(create_analyses_menu_router(), "on_treatment_stage")
    session = AsyncMock()
    session.get_ui_state.return_value = {"opened_contact_id": 42}
    cb = MagicMock()
    cb.from_user.id = 99
    cb.message.message_id = 555
    callback_answer = MagicMock()
    with (
        patch(
            "apps.potential.services.safe_fetch.safe_fetch_card",
            new_callable=AsyncMock,
            return_value=card,
        ),
        patch(
            f"{_FLOW_MODULE}.enter_conveyor_treatment",
            new_callable=AsyncMock,
        ) as mock_enter,
    ):
        await handler(
            cb=cb,
            callback_answer=callback_answer,
            state=await _fsm(),
            card_fetcher=AsyncMock(),
            session=session,
        )
    return mock_enter, callback_answer


async def test_cure_first_click_enters_flow_not_popup() -> None:
    card = _card(VerdictPlanState(steps=(_step(1, "treatment"),)))
    mock_enter, callback_answer = await _click_treatment(card)
    mock_enter.assert_awaited_once()
    # The popup arm never ran — .text stayed the untouched mock attribute.
    assert not isinstance(callback_answer.text, str)


async def test_no_plan_click_still_gets_popup() -> None:
    from apps.potential.features.potential_pipeline.templates.track_b_menu import (
        TrackBMenuTemplates,
    )

    card = _card(VerdictPlanState())
    mock_enter, callback_answer = await _click_treatment(card)
    mock_enter.assert_not_awaited()
    assert callback_answer.text == TrackBMenuTemplates.popup_treatment_not_active()


@patch(f"{_FLOW_MODULE}.edit_message", new_callable=AsyncMock)
@patch(f"{_FLOW_MODULE}.build_flow_screen_text", return_value="header")
async def test_enter_conveyor_treatment_seeds_fsm(
    mock_build_text: MagicMock,
    mock_edit: AsyncMock,
) -> None:
    cb = MagicMock()
    cb.from_user.id = 99
    cb.bot = MagicMock()
    cb.message = Message(
        message_id=555,
        date=datetime(2026, 7, 15, tzinfo=UTC),
        chat=Chat(id=99, type="private"),
    )
    card = MagicMock()
    card.events = [
        _ev(3, "doctor_verdict", {}),
        _ev(7, "doctor_verdict", {}),
        _ev(8, "action_scheduled", {}),
    ]
    state = await _fsm()
    await enter_conveyor_treatment(
        cb, state, 42, card=card, step=_step(2, "treatment")
    )
    assert await state.get_state() == VerdictTreatmentSG.waiting_input.state
    data = await state.get_data()
    assert data["conveyor_mode"] is True
    # f7 T14 bug #1: the STEP's own verdict id (3) — never the global max (7).
    assert data["conveyor_verdict_event_id"] == 3
    assert data["conveyor_plan_step"] == 2
    mock_edit.assert_awaited_once()


@patch(f"{_FLOW_MODULE}.repost_main_card_fresh", new_callable=AsyncMock)
@patch(f"{_FLOW_MODULE}.build_calendar")
async def test_stage2_conveyor_records_without_scheduled_event(
    mock_build_cal: MagicMock,
    mock_repost: AsyncMock,
) -> None:
    mock_cal = MagicMock()
    mock_cal.process_selection = AsyncMock(
        return_value=(True, datetime(2026, 8, 1)),
    )
    mock_build_cal.return_value = mock_cal
    handler = _handler(
        create_verdict_treatment_flow_router(), "stage2_calendar_step"
    )
    card = MagicMock()
    card.doctor_1st.scheduled_event_id = None  # the legacy path would dead-end
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card.return_value = card
    recorder = AsyncMock()
    state = await _fsm()
    await state.update_data(
        contact_id=42,
        entry_msg_id=555,
        full_ru="железо",
        full_uz="temir",
        description_lang="ru",
        description_normalized=True,
        conveyor_mode=True,
        conveyor_verdict_event_id=7,
        conveyor_plan_step=2,
    )
    cb = MagicMock()
    cb.from_user.id = 99
    await handler(
        cb=cb,
        callback_data=MagicMock(),
        state=state,
        recorder=recorder,
        card_fetcher=card_fetcher,
        pot_session=AsyncMock(),
        bot=MagicMock(),
        settings=MagicMock(),
    )
    recorder.record_conveyor_treatment.assert_awaited_once_with(
        contact_id=42,
        telegram_id=99,
        verdict_event_id=7,
        plan_step=2,
        original_lang="ru",
        normalized_by_llm=True,
        treatment_end_date=date(2026, 8, 1),
        full_ru="железо",
        full_uz="temir",
    )
    recorder.record_verdict_treatment.assert_not_awaited()
    assert await state.get_state() is None  # cleared on SAVE
