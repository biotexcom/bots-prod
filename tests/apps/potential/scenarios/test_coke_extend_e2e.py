"""E2E: full КОК-extend chain through the real dispatcher + mock server.

Click [📅 Продлить] → type a reason → CLI normalizes (placeholder + animation) →
[✅ Подтвердить] → translation step → `extend_coke` writes the event → card
re-renders. This is the chain the lower-level unit tests do NOT cover (they call
handle_confirm_callback directly).

Asserts the user-visible outcome end-to-end: the extension event persists AND
no transient waiting-phrase placeholder is left dangling after the card
re-renders (run_once deletes its placeholder when the answer is ready).
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import date
from typing import Any

import asyncpg
import pytest

from apps.potential.features.potential_pipeline.callbacks import (
    PeriodSub,
    PeriodSubAction,
    PotListOpen,
)
from apps.potential.models.enums import EventType
from apps.potential.models.period_enums import CokeKind
from apps.potential.providers.normalizer import NormalizerProcessManager
from apps.potential.repositories.candidate_events_repo import CandidateEventsRepository
from apps.potential.services.period_service import PeriodService
from apps.potential.services.track_state.period import compute_coke
from db.migrate import run_migrations
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.llm.engine.claude_process_manager import StreamEvent
from libs.templates.main_keyboard import TabSwitch
from libs.templates.waiting_phrases import _PHRASES
from tests.conftest import create_test_contact_pg

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]

_TID = 70_007
_REASON = "Врач назначил вторую упаковку КОК."
_WAITING_PHRASES = {phrase for pair in _PHRASES for phrase in pair}


async def _fake_send(
    chat_id: int, prompt: str, **_kw: Any
) -> AsyncIterator[StreamEvent]:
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
    pre = compute_coke(await repo.get_for_contact(contact.id), now=date(2026, 5, 30))
    assert pre.kind == CokeKind.ACTIVE
    assert pre.extension_count == 0

    # --- Wire the mocked Claude process manager (APP-scoped singleton). -------
    container = e2e_bot.dispatcher["dishka_container"]
    pm = await container.get(NormalizerProcessManager)
    pm.send = _fake_send
    pm.is_alive = lambda _tid: True

    # --- Drive the chain through the real dispatcher. ------------------------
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
    post = compute_coke(await repo.get_for_contact(contact.id), now=date(2026, 5, 30))
    assert post.kind == CokeKind.ACTIVE
    assert post.extension_count == 1, "продление должно записать coke_extended событие"

    # --- Assert: no transient waiting-phrase placeholder is left dangling. ---
    # run_once sends a placeholder + animation, then deletes it when the answer
    # is ready — no waiting phrase should linger after the card re-rendered.
    live_bot_texts = {m.text for m in e2e_bot.get_bot_messages()}
    assert not (live_bot_texts & _WAITING_PHRASES), (
        "a waiting-phrase placeholder was left dangling instead of being deleted"
    )
