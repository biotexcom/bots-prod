"""Phase S8 — Block 1.A: Full-flow E2E scenarios.

Drives /start → batch list → contact card → tab switch through the real
aiogram dispatcher chain via mock_server. Per the plan §"Test infrastructure
rules" — all real except external boundaries (LLM/Unitalk/Bot).
"""

from __future__ import annotations

import asyncpg
import pytest

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]


# =============================================================================
# 1.A.0: /start with seeded contacts shows the batch list
# =============================================================================


async def test_e2e_start_with_seeded_contacts_renders_batch_list(  # type: ignore[no-untyped-def]
    e2e_bot, seeded_trainee, seeded_contacts_factory, test_pool: asyncpg.Pool
) -> None:
    # Arrange: seed 2 contacts with 'new' status (per Contact defaults), assigned to trainee
    del seeded_trainee
    contacts = await seeded_contacts_factory(count=2, name="Иванова Анна")
    for c in contacts:
        await test_pool.execute(
            "UPDATE call_bot.contacts SET assigned_to = $1, status = 'new' WHERE id = $2",
            70_007,
            c.id,
        )

    # Act
    await e2e_bot.send_message("/start")

    # Assert: bot sent both anchor + main message; main contains batch header
    msgs = e2e_bot.get_bot_messages()
    assert len(msgs) >= 2, f"expected anchor + main, got {len(msgs)}"
    main_text = msgs[-1].text or ""
    assert "Контакты для обзвона" in main_text or "обработано" in main_text, (
        f"main message missing batch header: {main_text[:200]!r}"
    )


# =============================================================================
# 1.A.2: Tab switch obzvon → potential
# =============================================================================


async def test_e2e_tab_switch_obzvon_to_potential(  # type: ignore[no-untyped-def]
    e2e_bot, seeded_trainee
) -> None:
    del seeded_trainee
    # /start lands in obzvon tab
    await e2e_bot.send_message("/start")

    # Click the potential tab anchor button
    from libs.templates.main_keyboard import TabSwitch

    await e2e_bot.click_button(TabSwitch(to="potential").pack())

    # Assert: Redis active_tab flipped (read via the bot's Redis client)
    raw_tab = await e2e_bot._redis.hget("call:session:70007", "active_tab")
    assert raw_tab == "potential", f"expected active_tab='potential', got {raw_tab!r}"


# =============================================================================
# 1.A.3: Already-active tab tap shows toast (popup)
# =============================================================================


async def test_e2e_tap_already_active_tab_shows_popup(  # type: ignore[no-untyped-def]
    e2e_bot, seeded_trainee
) -> None:
    del seeded_trainee
    await e2e_bot.send_message("/start")  # active = obzvon

    from libs.templates.main_keyboard import TabSwitch

    # Tap the SAME tab again
    await e2e_bot.click_button(TabSwitch(to="obzvon").pack())

    # Assert: a callback answer was sent with the bilingual toast text
    answers = e2e_bot.get_callback_answers()
    assert answers, "expected an answerCallbackQuery for already-active tap"
    last_text = answers[-1].data.get("text", "") or ""
    assert "уже активна" in last_text or "allaqachon faol" in last_text, (
        f"expected bilingual toast, got {last_text!r}"
    )
