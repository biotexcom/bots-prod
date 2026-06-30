"""E2E: fresh ad lead surfaces on top with 📣 (persists per list);
a live contact whose phone matches a trashed record shows the archive note."""

from __future__ import annotations

from typing import cast

import asyncpg
import pytest

from apps.call_bot.features.trainee.callbacks import TraineeAction
from apps.call_bot.repositories.redis_call_state import RedisCallState
from libs.templates.channel_icons import TELEGRAM_ICON

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]

_TG = 70_007


def _find_button(e2e_bot, contact_id: int):  # type: ignore[no-untyped-def]
    """Return the inline button dict for a contact across all bot messages."""
    cd = TraineeAction(action="contact", contact_id=contact_id).pack()
    for msg in e2e_bot.get_bot_messages():
        markup = msg.reply_markup
        if not markup:
            continue
        for row in markup.get("inline_keyboard", []):
            for button in row:
                if button.get("callback_data") == cd:
                    return button
    return None


async def _assign_ad_lead(pool: asyncpg.Pool) -> int:
    contact_id = await pool.fetchval(
        "INSERT INTO call_bot.contacts (name, status, source, assigned_to) "
        "VALUES ('Реклама', 'assigned', 'telegram_ad', $1) RETURNING id",
        _TG,
    )
    return cast(int, contact_id)


async def _assign_plain(pool: asyncpg.Pool) -> int:
    contact_id = await pool.fetchval(
        "INSERT INTO call_bot.contacts (name, status, assigned_to) "
        "VALUES ('Обычная', 'assigned', $1) RETURNING id",
        _TG,
    )
    return cast(int, contact_id)


async def test_fresh_ad_lead_badge_persists_until_rebuild(  # type: ignore[no-untyped-def]
    e2e_bot, seeded_trainee, test_pool: asyncpg.Pool
) -> None:
    """A fresh ad lead shows the 📣 badge on /start; choosing an итог does NOT
    drop it — the badge persists for the whole current list and only reverts to
    a number on the next 🔄 Новый список rebuild. (The rebuild→number path is
    covered by the unit contiguity test; no extra E2E step.)"""
    del seeded_trainee
    ad_id = await _assign_ad_lead(test_pool)
    await _assign_plain(test_pool)

    # First /start: the fresh ad lead carries the plain 📣 badge.
    await e2e_bot.send_message("/start")
    ad_btn = _find_button(e2e_bot, ad_id)
    assert ad_btn is not None, "ad lead button not rendered"
    assert ad_btn.get("text") == TELEGRAM_ICON
    assert ad_btn.get("icon_custom_emoji_id") is None

    # An итог is chosen (mirrored into the Redis call state, as the disposition
    # handler does).
    call_state = RedisCallState(e2e_bot._redis)
    await call_state.set_disposition(_TG, ad_id, "no_answer")

    # Second /start re-renders the SAME stable Redis batch → fresh_ad_ids is
    # unchanged → the badge persists until 🔄 Новый список rebuilds the list.
    await e2e_bot.send_message("/start")
    ad_btn2 = _find_button(e2e_bot, ad_id)
    assert ad_btn2 is not None
    assert ad_btn2.get("text") == TELEGRAM_ICON


async def test_archive_block_on_card(  # type: ignore[no-untyped-def]
    e2e_bot, seeded_trainee, test_pool: asyncpg.Pool
) -> None:
    """A live assigned contact whose phone matches a trashed record shows the
    «Ранее была в архиве» note at the bottom of its обзвон card."""
    del seeded_trainee
    phone = "998905554433"

    # Trashed record sharing the phone (surrogate trash_id; id keeps the
    # original contact number, now non-unique → link phones via trash_id).
    trash_id = await test_pool.fetchval(
        "INSERT INTO call_bot.contacts_trash (id, name, trash_reason, trashed_by) "
        "VALUES (910001, 'Архивная', 'wrong_gender', 1) RETURNING trash_id"
    )
    await test_pool.execute(
        "INSERT INTO call_bot.contact_phones_trash "
        "(contact_trash_id, phone, country_code, is_primary) "
        "VALUES ($1, $2, 'UZ', true)",
        trash_id,
        phone,
    )

    # Live assigned contact sharing that phone.
    live_id = await test_pool.fetchval(
        "INSERT INTO call_bot.contacts (name, status, assigned_to) "
        "VALUES ('Живая', 'assigned', $1) RETURNING id",
        _TG,
    )
    await test_pool.execute(
        "INSERT INTO call_bot.contact_phones "
        "(contact_id, phone, country_code, is_primary) "
        "VALUES ($1, $2, 'UZ', true)",
        live_id,
        phone,
    )

    await e2e_bot.send_message("/start")
    await e2e_bot.click_button(
        TraineeAction(action="contact", contact_id=live_id).pack()
    )

    texts = " ".join(msg.text or "" for msg in e2e_bot.get_bot_messages())
    assert "архиве" in texts, f"archive note missing from card: {texts[:300]!r}"
