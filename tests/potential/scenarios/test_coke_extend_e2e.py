"""E2E: full КОК-extend chain through the real dispatcher + mock server.

Click [📅 Продлить] → type a reason → CLI normalizes (streamed draft) →
[✅ Подтвердить] → translation step → `extend_coke` writes the event → card
re-renders. This is the chain the lower-level test_text_input_cli_draft_flow.py
does NOT cover (it calls handle_confirm_callback directly).

Asserts the user-visible outcome of the draft-blank fix end-to-end: after the
card re-renders, NO streaming draft is left showing a waiting phrase — every
draft frame is blanked (zero-width).

The waiting animation is patched to a deterministic one-frame coroutine: it
emits a single "Настраиваю ответ." frame, then parks. `_fake_send` yields once
to let that frame land before the stream ends. This makes the test
regression-catching: WITHOUT the fix the translation draft keeps that frame
(the old finally sent an unrelated real message and never blanked the draft),
so the "all drafts blank" assertion fails. A fully-silent animation would
false-pass, since the old code would simply never create the translation draft.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import date
from unittest.mock import patch

import asyncpg
import pytest

from db.migrate import run_migrations
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.services.claude_process_manager import StreamEvent
from libs.templates.main_keyboard import TabSwitch
from potential.features.potential_pipeline.callbacks import (
    PeriodSub,
    PeriodSubAction,
    PotListOpen,
)
from potential.models.enums import EventType
from potential.models.period_enums import CokeKind
from potential.providers.normalizer import NormalizerProcessManager
from potential.repositories.candidate_events_repo import CandidateEventsRepository
from potential.services.period_service import PeriodService
from potential.services.track_state.period import compute_track_a
from tests.conftest import create_test_contact_pg

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]

_TID = 70_007
_ZERO_WIDTH = "​"
_REASON = "Врач назначил вторую упаковку КОК."
_WAIT_FRAME = "🔧 Настраиваю ответ."


async def _one_frame_animation(bot: object, chat_id: int, draft_id: int) -> None:
    """Emit exactly one waiting frame, then park until cancelled in the finally.

    Sending the frame fully (awaited) before parking makes ordering
    deterministic: frame lands, then the flow's finally blanks the draft. The
    cancel hits the sleep, never an in-flight send, so there is no race.
    """
    await bot.send_message_draft(  # type: ignore[attr-defined]
        chat_id=chat_id, draft_id=draft_id, text=_WAIT_FRAME
    )
    while True:  # pragma: no cover - cancelled while sleeping
        await asyncio.sleep(3600)


async def _fake_send(chat_id: int, prompt: str) -> AsyncIterator[StreamEvent]:
    """Stand-in Claude stream: one terminal event carrying the normalized text.

    The `sleep(0)` yields control so the waiting animation emits its frame
    before the stream ends. Used for BOTH the normalization send and the
    translation send — the test asserts the persisted event + draft state, not
    the exact RU/UZ wording.
    """
    await asyncio.sleep(0)
    yield StreamEvent(kind="end", text=_REASON)


async def test_coke_extend_full_chain_blanks_draft_and_persists_event(  # type: ignore[no-untyped-def]
    e2e_bot,
    seeded_trainee,
    test_pool: asyncpg.Pool,
) -> None:
    del seeded_trainee
    await run_migrations(test_pool)

    # --- Seed: contact in pipeline (assigned, hot) with an ACTIVE coke. -------
    contact = await create_test_contact_pg(test_pool, name="Coke Extend E2E")
    await test_pool.execute(
        "UPDATE call_bot.contacts SET status = 'hot', assigned_to = $1, "
        "pipeline_added_at = now() WHERE id = $2",
        _TID,
        contact.id,
    )
    repo = CandidateEventsRepository(test_pool)
    await repo.append(
        contact_id=contact.id,
        event_type=EventType.ADDED_TO_PIPELINE,
        payload={},
        created_by=_TID,
    )
    period = PeriodService(writer=repo, bulk=repo)
    waiting_id = await period.save_waiting_period(
        contact_id=contact.id, telegram_id=_TID, expected_date=date(2026, 5, 1)
    )
    await period.complete_period_waiting(
        contact_id=contact.id,
        telegram_id=_TID,
        previous_waiting_event_id=waiting_id,
        period_date=date(2026, 5, 1),
    )
    await period.start_coke(
        contact_id=contact.id, telegram_id=_TID, start_date=date(2026, 5, 14)
    )
    pre = compute_track_a(await repo.get_for_contact(contact.id), now=date(2026, 5, 30))
    assert pre.coke_kind == CokeKind.ACTIVE
    assert pre.extension_count == 0

    # --- Wire the mocked Claude process manager (APP-scoped singleton). -------
    container = e2e_bot.dispatcher["dishka_container"]
    pm = await container.get(NormalizerProcessManager)
    pm.send = _fake_send
    pm.is_alive = lambda _tid: True

    # --- Drive the chain through the real dispatcher. ------------------------
    with (
        patch("libs.services.claude_streaming.waiting_animation", _one_frame_animation),
        patch("libs.flows.text_input_cli.waiting_animation", _one_frame_animation),
    ):
        await e2e_bot.send_message("/start")
        await e2e_bot.click_button(TabSwitch(to="potential").pack())
        await e2e_bot.click_button(PotListOpen(contact_id=contact.id).pack())

        # [📅 Продлить] → enters waiting_input, edits card to the prompt.
        await e2e_bot.click_button(
            PeriodSub(action=PeriodSubAction.COKE_EXTEND, contact_id=contact.id).pack()
        )
        # Type the reason → CLI normalization → review with [✅ Подтвердить].
        await e2e_bot.send_message(_REASON)
        # Confirm → translation → extend_coke → card re-render.
        await e2e_bot.click_button(FlowStepCb(step=FlowStepAction.CONFIRM).pack())

    # --- Assert: extension persisted. ---------------------------------------
    post = compute_track_a(
        await repo.get_for_contact(contact.id), now=date(2026, 5, 30)
    )
    assert post.coke_kind == CokeKind.ACTIVE
    assert post.extension_count == 1, "продление должно записать coke_extended событие"

    # --- Assert: no streaming draft is left showing a waiting phrase. --------
    drafts = e2e_bot.get_drafts()
    assert drafts, "flow must have streamed at least one draft"
    for draft in drafts:
        assert draft.text == _ZERO_WIDTH, (
            f"draft {draft.draft_id} left dangling with {draft.text!r} "
            f"instead of being blanked before the card re-rendered"
        )
