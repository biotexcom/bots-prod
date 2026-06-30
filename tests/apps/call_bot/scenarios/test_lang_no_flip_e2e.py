"""E2E regression: an Uzbek manager sees Uzbek immediately, no ru->uz flip.

The override `_lang_var.set(call_state.lang)` inside the tab-switch render
painted Russian for a NOT-yet-called contact (call_state.lang defaults to
"ru"). Removing it keeps the live LangMiddleware value (uz). The card-open +
switch-to-обзвон state is gated by _card_open_block, so we reach _fetch_card
by seeding active_tab + current_contact_id via the real session repo
(reachable-by-construction).
"""

from __future__ import annotations

from collections.abc import AsyncIterator

import asyncpg
import pytest
import pytest_asyncio

from apps.call_bot.repositories.redis_session import RedisTraineeSession
from db.migrate import run_migrations
from libs.core.config import Settings
from libs.templates.main_keyboard import TabSwitch
from tests.mock_server import MockTelegramBot
from tests.mock_server.e2e_harness import build_e2e_bot

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]

_TG = 70_007  # matches seeded_trainee + the uz e2e bot user_id


@pytest_asyncio.fixture(loop_scope="session")
async def e2e_bot_uz(
    test_pool: asyncpg.Pool, cleanup_pg: None, settings: Settings
) -> AsyncIterator[MockTelegramBot]:
    """An e2e bot whose simulated user has language_code='uz'."""
    del cleanup_pg
    await run_migrations(test_pool)
    async for mock_bot in build_e2e_bot(test_pool, settings, language_code="uz"):
        yield mock_bot


async def _seed_contact(pool: asyncpg.Pool) -> int:
    contact_id: int = await pool.fetchval(
        """INSERT INTO call_bot.contacts (name, status, assigned_to, noanswer_streak)
           VALUES ('Kandidatka', 'assigned', $1, 0) RETURNING id""",
        _TG,
    )
    return contact_id


async def test_uz_manager_sees_uzbek_card_on_tab_switch_no_flip(  # type: ignore[no-untyped-def]
    e2e_bot_uz, seeded_trainee, test_pool: asyncpg.Pool
) -> None:
    del seeded_trainee
    # /start installs the obzvon main message (active_tab="obzvon").
    await e2e_bot_uz.send_message("/start")
    contact_id = await _seed_contact(test_pool)

    session = RedisTraineeSession(e2e_bot_uz._redis)
    main_msg_id = await session.get_main_msg_id(_TG)
    assert main_msg_id is not None

    # Reachable-by-construction: a not-yet-called card is "open" while the
    # active tab is "потенциальные" (the natural transition is blocked, so we
    # seed it). Switching back to обзвон then runs _fetch_card.
    await session.save_current_contact_id(_TG, contact_id)
    await session.save_active_tab(_TG, "potential")

    # Switch to обзвон — the update carries language_code="uz" -> _lang_var=uz.
    await e2e_bot_uz.click_button(TabSwitch(to="obzvon").pack())

    main = e2e_bot_uz.get_message(main_msg_id)
    assert main is not None
    assert main.text is not None
    # Uzbek header from the first render — the override no longer forces ru.
    assert "📋 Kontakt kartasi" in main.text
    assert "📋 Карточка контакта" not in main.text
