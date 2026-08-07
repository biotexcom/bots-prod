"""Two-rooms E2E — the REAL pair through the production dispatcher.

Post-work addition (lab-acceptance-queue): every other board scenario runs the
pre-two-rooms single-chat shape, so nothing dispatcher-level proved the twin
room gets its copy of anything. Two RED-probed handler gaps motivated this file
(deleting the confirm-row mirror call, or the whole refusal branch, kept 917
tests green) — a two-room journey through the REAL BoardService/SendService
catches that class for free.

Real services/repos over real PG + fakeredis; only the Bot is the mock server.
"""

from __future__ import annotations

import pytest

from apps.lab.models.enums import LabProgram
from apps.lab.services.lab_send_watchman import drain_pending_surface_tasks
from apps.lab.services.send_service import SendService
from tests.apps.lab.scenarios.conftest import GROUP_ID, RU_GROUP_ID
from tests.mock_server import MockTelegramBot

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]


async def _create_send(bot: MockTelegramBot) -> int:
    container = bot._lab_container  # type: ignore[attr-defined]
    async with container() as rc:
        svc: SendService = await rc.get(SendService)
        sid = await svc.create_send(
            lab_id=7, program=LabProgram.SURROGATE, passport_file_id="passport-file"
        )
    await drain_pending_surface_tasks()
    return sid


async def test_a_send_posts_her_card_into_both_rooms_each_in_its_language(
    lab_e2e_bot_two_rooms: MockTelegramBot,
) -> None:
    await _create_send(lab_e2e_bot_two_rooms)

    uz_card = lab_e2e_bot_two_rooms.chat_state.find_message_with_button(
        GROUP_ID, "✅ Keldi"
    )
    ru_card = lab_e2e_bot_two_rooms.chat_state.find_message_with_button(
        RU_GROUP_ID, "✅ Пришла"
    )
    assert uz_card is not None, "the UZ room never got its board card"
    assert ru_card is not None, "the twin room never got its board card in Russian"


async def test_the_confirm_row_and_its_back_out_reach_the_twin_room(
    lab_e2e_bot_two_rooms: MockTelegramBot,
) -> None:
    """`77ca09535` end-to-end: an arrival press in the UZ room swaps the RU
    room's card to ITS confirm row; ◀ backs BOTH rooms out again."""
    bot = lab_e2e_bot_two_rooms
    await _create_send(bot)

    await bot.click_button_by_text("✅ Keldi")
    ru_confirm = bot.chat_state.find_message_with_button(RU_GROUP_ID, "✅ Да, пришла")
    assert ru_confirm is not None, "the twin room's card kept its old keyboard"

    await bot.click_button_by_text("◀ Yo'q")
    ru_restored = bot.chat_state.find_message_with_button(RU_GROUP_ID, "✅ Пришла")
    assert ru_restored is not None, "the back-out never restored the twin room"
