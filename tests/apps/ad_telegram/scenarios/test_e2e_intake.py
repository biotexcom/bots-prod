"""E2E: a non-manager fills the form and a real ad contact is created."""

from __future__ import annotations

import asyncpg
import pytest

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]

from tests.mock_server import MockTelegramBot  # noqa: E402

_AD_RECEIVER_TG = 5_500_001


async def _seed_ad_receiver(pool: asyncpg.Pool) -> None:
    await pool.execute(
        "INSERT INTO call_bot.managers"
        " (telegram_id, pseudonym, role, is_active, receives_ad_leads)"
        " VALUES ($1, 'Дилноза', 'trainee', true, true)"
        " ON CONFLICT (telegram_id) DO UPDATE SET receives_ad_leads = true",
        _AD_RECEIVER_TG,
    )


async def test_full_happy_path_creates_assigned_ad_contact(
    ad_e2e_bot: MockTelegramBot, test_pool: asyncpg.Pool
) -> None:
    await _seed_ad_receiver(test_pool)
    await ad_e2e_bot.send_message("/start")
    await ad_e2e_bot.click_button_by_text("📝 Оставить заявку")
    await ad_e2e_bot.send_message("Гулнора")
    await ad_e2e_bot.send_message("27")
    await ad_e2e_bot.send_message("998 90 123 45 67")
    await ad_e2e_bot.click_button_by_text("✅ Отправить")

    last = ad_e2e_bot.get_last_bot_message()
    assert last is not None and last.text and "Дилноза" in last.text

    row = await test_pool.fetchrow(
        "SELECT status, source, assigned_to, disposition, ad_first_called_at"
        " FROM call_bot.contacts WHERE source = 'telegram_ad' ORDER BY id DESC LIMIT 1"
    )
    assert row is not None
    assert row["status"] == "assigned"
    assert row["assigned_to"] == _AD_RECEIVER_TG
    assert row["disposition"] is None
    assert row["ad_first_called_at"] is None
    phones = await test_pool.fetch(
        "SELECT phone, is_primary, has_telegram FROM call_bot.contact_phones"
        " WHERE contact_id = (SELECT id FROM call_bot.contacts"
        " WHERE source='telegram_ad' ORDER BY id DESC LIMIT 1)"
    )
    assert len(phones) == 1
    assert phones[0]["phone"] == "998901234567"
    assert phones[0]["is_primary"] is True
    assert phones[0]["has_telegram"] is False


async def test_out_of_range_age_creates_no_contact(
    ad_e2e_bot: MockTelegramBot, test_pool: asyncpg.Pool
) -> None:
    before = await test_pool.fetchval("SELECT count(*) FROM call_bot.contacts")
    await ad_e2e_bot.send_message("/start")
    await ad_e2e_bot.click_button_by_text("📝 Оставить заявку")
    await ad_e2e_bot.send_message("Гулнора")
    await ad_e2e_bot.send_message("45")
    after = await test_pool.fetchval("SELECT count(*) FROM call_bot.contacts")
    assert after == before


async def test_non_uz_phone_creates_no_contact(
    ad_e2e_bot: MockTelegramBot, test_pool: asyncpg.Pool
) -> None:
    await _seed_ad_receiver(test_pool)
    before = await test_pool.fetchval("SELECT count(*) FROM call_bot.contacts")
    await ad_e2e_bot.send_message("/start")
    await ad_e2e_bot.click_button_by_text("📝 Оставить заявку")
    await ad_e2e_bot.send_message("Гулнора")
    await ad_e2e_bot.send_message("27")
    await ad_e2e_bot.send_message(
        "+79161234567"
    )  # foreign → rejected, stays in phone step
    after = await test_pool.fetchval("SELECT count(*) FROM call_bot.contacts")
    assert after == before


async def test_repeat_submission_blocked_no_second_contact(
    ad_e2e_bot: MockTelegramBot, test_pool: asyncpg.Pool
) -> None:
    await _seed_ad_receiver(test_pool)
    await ad_e2e_bot.send_message("/start")
    await ad_e2e_bot.click_button_by_text("📝 Оставить заявку")
    await ad_e2e_bot.send_message("Гулнора")
    await ad_e2e_bot.send_message("27")
    await ad_e2e_bot.send_message("998 90 123 45 67")
    await ad_e2e_bot.click_button_by_text("✅ Отправить")
    count_after_first = await test_pool.fetchval(
        "SELECT count(*) FROM call_bot.contacts WHERE source='telegram_ad'"
    )
    # /start again ALWAYS re-shows the greeting (the repeat guard moved off
    # /start to the «Оставить заявку» tap); tapping it shows "already submitted"
    # and opens no new form — so no second contact is ever created.
    await ad_e2e_bot.send_message("/start")
    await ad_e2e_bot.click_button_by_text("📝 Оставить заявку")
    last = ad_e2e_bot.get_last_bot_message()
    assert last is not None and last.text and "уже оставили" in last.text
    count_after_repeat = await test_pool.fetchval(
        "SELECT count(*) FROM call_bot.contacts WHERE source='telegram_ad'"
    )
    assert count_after_repeat == count_after_first
