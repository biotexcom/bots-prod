"""S10 regression: PotCard action buttons survive a compound-flow SAVE.

Reproduces the manual-UAT bug from 2026-04-27: clicking any PotCard
action button AFTER a successful compound-flow SAVE showed
`⚠️ Сессия истекла, начни заново`. The fix sources `contact_id`
from `RedisPotentialSession.opened_contact_id`, which `state.clear()`
does NOT touch (FSM = per-flow scratch; session = per-card-view scratch).

Drives a real aiogram dispatcher via `e2e_bot`. Simulates a compound-flow
SAVE by directly clearing the FSM hash in Redis (the SAVE handlers do
`await state.clear()` — equivalent effect, much smaller fixture surface
than driving the full compound flow end-to-end). The session-side
`opened_contact_id` written by `PotListOpen` MUST survive that clear and
be readable by the next PotCard click.

Originally exercised via [📜 История] (deleted in S14 Phase 6); now uses
[🗑 В архив] which hits the same `popup_session_expired` guard at
`handlers/card.py::handle_pot_card_action` line 155.

Phase S10 spec: `.claude/rules/development-plan.md` §"Phase S10".
Architecture: `docs/potential/architecture.md §20`.
"""

from __future__ import annotations

import asyncpg
import pytest

from potential.features.potential_pipeline.callbacks import CardAction, PotCard
from potential.models.enums import EventType
from potential.repositories.candidate_events_repo import CandidateEventsRepository
from tests.conftest import create_test_contact_pg

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]


async def test_card_action_after_simulated_save_does_not_show_session_expired(  # type: ignore[no-untyped-def]
    e2e_bot,
    seeded_trainee,
    test_pool: asyncpg.Pool,
) -> None:
    """End-to-end regression: opened_contact_id survives FSM clear.

    1. Seed: contact in pipeline (status=hot, ADDED_TO_PIPELINE event).
    2. /start, switch to potential tab, click contact -> PotListOpen.
       This persists opened_contact_id=<id> in pot:session:{tid}.
    3. Wipe the FSM hash directly in Redis (mirrors `state.clear()`).
    4. Click 🗑 В архив -> dispatcher reads opened_contact_id from
       session and proceeds. Pre-S10 this would have surfaced
       popup_session_expired ("⚠️ Сессия истекла, начни заново").
    """
    del seeded_trainee
    tid = 70_007

    # 1. Seed contact + ADDED_TO_PIPELINE event.
    contact = await create_test_contact_pg(test_pool, name="S10 Repro")
    await test_pool.execute(
        "UPDATE call_bot.contacts SET status = 'hot', assigned_to = $1, "
        "pipeline_added_at = now() WHERE id = $2",
        tid,
        contact.id,
    )
    events_repo = CandidateEventsRepository(test_pool)
    await events_repo.append(
        contact_id=contact.id,
        event_type=EventType.ADDED_TO_PIPELINE,
        payload={},
        created_by=tid,
    )

    # 2. /start lands in obzvon tab; flip to potential.
    await e2e_bot.send_message("/start")
    from libs.templates.main_keyboard import TabSwitch

    await e2e_bot.click_button(TabSwitch(to="potential").pack())

    # 3. Open the contact card via PotListOpen -- this writes
    #    opened_contact_id=<contact.id> into pot:session:{tid}.
    from potential.features.potential_pipeline.callbacks import PotListOpen

    await e2e_bot.click_button(PotListOpen(contact_id=contact.id).pack())

    # Sanity: opened_contact_id is now persisted.
    raw_open = await e2e_bot._redis.hget(
        f"pot:session:{tid}",
        "opened_contact_id",
    )
    assert raw_open == str(contact.id), (
        f"PotListOpen must persist opened_contact_id; got {raw_open!r}"
    )

    # 4. Simulate a compound-flow SAVE -- the SAVE handler calls
    #    `await state.clear()`, which deletes the FSM hash for this
    #    (bot, chat, user). aiogram's RedisStorage uses
    #    DefaultKeyBuilder(with_destiny=True, with_bot_id=True) which
    #    produces keys like "fsm:{bot_id}:{chat_id}:{user_id}:..."  --
    #    rather than reverse-engineering the schema we just scan and
    #    delete every "fsm:*" key whose value-set contains the trainee.
    fsm_keys = []
    async for key in e2e_bot._redis.scan_iter(match="fsm:*"):
        fsm_keys.append(key)
    if fsm_keys:
        await e2e_bot._redis.delete(*fsm_keys)

    # opened_contact_id is unaffected by the FSM clear.
    raw_open_after_clear = await e2e_bot._redis.hget(
        f"pot:session:{tid}",
        "opened_contact_id",
    )
    assert raw_open_after_clear == str(contact.id), (
        "opened_contact_id must survive FSM clear (the whole point of S10)"
    )

    # 5. Click 🗑 В архив. Pre-S10: popup_session_expired. Post-S10:
    #    dispatcher proceeds (the archive preconfirm flow runs -- the
    #    assertion is strictly that popup_session_expired does NOT appear).
    await e2e_bot.click_button(PotCard(action=CardAction.ARCHIVE).pack())

    # Assert no callback answer carries the session-expired text.
    answers = e2e_bot.get_callback_answers()
    expired_substring = "Сессия истекла"
    expired_substring_uz = "Sessiya tugadi"
    for ans in answers:
        text = ans.data.get("text", "") or ""
        assert expired_substring not in text, (
            f"S10 regression: popup_session_expired surfaced after FSM clear: {text!r}"
        )
        assert expired_substring_uz not in text, f"S10 regression (UZ): {text!r}"
