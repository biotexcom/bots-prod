"""Phase S8 — Block 1.F (HTML escape) + 1.H (resilience).

PM-S8-1 lock: HTML escape tests pass false-green on a mock without
parse_mode validation. With Task 1's validate_html_parse_mode in place,
these tests prove the escape pipeline works.
"""

from __future__ import annotations

from datetime import UTC, datetime

import asyncpg
import pytest

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]


# =============================================================================
# 1.F.1 — HTML escape in contact name (S7 review C3 lock)
# =============================================================================


async def test_e2e_html_escape_in_contact_name(  # type: ignore[no-untyped-def]
    e2e_bot, seeded_trainee, test_pool: asyncpg.Pool
) -> None:
    """Contact name containing `<script>` must NOT crash the bot's render."""
    del seeded_trainee
    await test_pool.execute(
        """INSERT INTO call_bot.contacts
           (name, status, assigned_to, pipeline_added_at)
           VALUES ($1, 'hot', $2, $3)""",
        "<script>alert(1)</script>",
        70_007,
        datetime.now(UTC),
    )
    cid = await test_pool.fetchval(
        "SELECT id FROM call_bot.contacts WHERE assigned_to = $1 LIMIT 1",
        70_007,
    )
    await test_pool.execute(
        """INSERT INTO call_bot.candidate_events
           (contact_id, event_type, payload, created_by)
           VALUES ($1, 'added_to_pipeline', '{}'::jsonb, $2)""",
        cid,
        70_007,
    )

    await e2e_bot.send_message("/start")
    from libs.templates.main_keyboard import TabSwitch

    # If the production code emits raw `<script>` instead of `&lt;script&gt;`,
    # validate_html_parse_mode rejects → TelegramBadRequest propagates →
    # this test FAILS. PM-S8-1 mitigation in action.
    await e2e_bot.click_button(TabSwitch(to="potential").pack())

    # Sanity: no error, list rendered
    last = e2e_bot.get_last_bot_message()
    assert last is not None, "no list message after tab switch"
    assert last.text is not None


# =============================================================================
# 1.H.1 — Empty list (no contacts) renders empty placeholder, no crash
# =============================================================================


async def test_e2e_empty_list_first_start(  # type: ignore[no-untyped-def]
    e2e_bot, seeded_trainee
) -> None:
    """Fresh trainee, zero contacts → empty placeholder, no crash."""
    del seeded_trainee
    await e2e_bot.send_message("/start")

    msgs = e2e_bot.get_bot_messages()
    assert len(msgs) >= 1, "no bot messages after /start with empty pipeline"
    main_text = msgs[-1].text or ""
    # Empty-state placeholder OR the empty batch text
    assert (
        "Свободных" in main_text
        or "Нет контактов" in main_text
        or "обработано" in main_text
    ), f"unexpected empty-state text: {main_text[:200]!r}"


# =============================================================================
# 1.H.2 — RedisStorage TTL contract: state survives bot teardown (PM-S8-6)
# =============================================================================


async def test_e2e_fsm_state_round_trips_through_redis_storage(  # type: ignore[no-untyped-def]
    e2e_bot, seeded_trainee
) -> None:
    """Pre-seed FSM state, boot a fresh storage on the same FakeRedis,
    confirm read-back. Locks the key-builder contract (PM-S8-6)."""
    del seeded_trainee
    from datetime import timedelta

    from aiogram.fsm.state import State, StatesGroup
    from aiogram.fsm.storage.base import DefaultKeyBuilder
    from aiogram.fsm.storage.redis import RedisStorage

    from tests.mock_server.helpers import seed_fsm_state

    class TestSG(StatesGroup):
        active = State()

    redis = e2e_bot._redis  # FakeRedis from fixture
    await seed_fsm_state(
        redis,
        telegram_id=70_007,
        chat_id=70_007,
        state=TestSG.active,
        data={"contact_id": 42, "stage": 1},
    )

    # Build a NEW storage on the same FakeRedis (simulates restart)
    fresh_storage = RedisStorage(
        redis=redis,
        key_builder=DefaultKeyBuilder(with_destiny=True, with_bot_id=True),
        state_ttl=timedelta(days=7),
        data_ttl=timedelta(days=7),
    )
    from aiogram.fsm.storage.base import StorageKey

    key = StorageKey(bot_id=1234567890, chat_id=70_007, user_id=70_007)
    state_str = await fresh_storage.get_state(key)
    data = await fresh_storage.get_data(key)

    assert state_str == "TestSG:active"
    assert data == {"contact_id": 42, "stage": 1}
