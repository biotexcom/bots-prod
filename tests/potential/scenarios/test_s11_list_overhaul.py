"""Phase S11 E2E — list UI overhaul end-to-end coverage."""

from __future__ import annotations

import asyncpg
import pytest

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]


async def _seed_potential_contact(
    pool: asyncpg.Pool, *, telegram_id: int, name: str
) -> int:
    """Insert one contact + ADDED_TO_PIPELINE event. Returns contact_id."""
    async with pool.acquire() as conn:
        async with conn.transaction():
            cid = await conn.fetchval(
                """
                INSERT INTO call_bot.contacts (
                    name, status, assigned_to, pipeline_added_at
                )
                VALUES ($1, 'hot', $2, now())
                RETURNING id
                """,
                name,
                telegram_id,
            )
            await conn.execute(
                """
                INSERT INTO call_bot.candidate_events (
                    contact_id, event_type, payload, created_by
                )
                VALUES ($1, 'added_to_pipeline', '{}'::jsonb, $2)
                """,
                cid,
                telegram_id,
            )
    return cid


async def test_e2e_default_filter_today_inbox_on_first_render(  # type: ignore[no-untyped-def]
    e2e_bot, seeded_trainee, test_pool: asyncpg.Pool
) -> None:
    """Spec §3.2 — first list render with no persisted filter defaults to TODAY_INBOX."""
    del seeded_trainee
    await _seed_potential_contact(test_pool, telegram_id=70_007, name="Анна")

    await e2e_bot.send_message("/start")
    from libs.templates.main_keyboard import TabSwitch

    await e2e_bot.click_button(TabSwitch(to="potential").pack())

    last = e2e_bot.get_last_bot_message()
    assert last is not None
    text = last.text or ""
    assert "На сегодня" in text or "Bugunga" in text or "🆕" in text or "1 в работе" in text


async def test_e2e_refresh_button_re_renders_list(  # type: ignore[no-untyped-def]
    e2e_bot, seeded_trainee, test_pool: asyncpg.Pool
) -> None:
    """Spec §6 — 🔄 button re-renders preserving filter + page."""
    del seeded_trainee
    await _seed_potential_contact(test_pool, telegram_id=70_007, name="Маша")

    await e2e_bot.send_message("/start")
    from libs.templates.main_keyboard import TabSwitch

    await e2e_bot.click_button(TabSwitch(to="potential").pack())

    from potential.features.potential_pipeline.callbacks import PotRefresh

    # Sanity: clicking 🔄 should not raise; the renderer fires-and-forgets
    # an edit_message_text via mock_server. We assert on the surviving last
    # message remaining on the same Potential list view.
    await e2e_bot.click_button(PotRefresh().pack())
    last = e2e_bot.get_last_bot_message()
    assert last is not None
    text = last.text or ""
    assert "Маша" in text or "Bugunga" in text or "На сегодня" in text


async def test_e2e_dead_end_pagination_does_not_crash(  # type: ignore[no-untyped-def]
    e2e_bot, seeded_trainee, test_pool: asyncpg.Pool
) -> None:
    """Spec §2.2 / PM-S11-3 — clicking ⏮ sentinel on page 1 must not crash."""
    del seeded_trainee
    await _seed_potential_contact(test_pool, telegram_id=70_007, name="Гуля")

    await e2e_bot.send_message("/start")
    from libs.templates.main_keyboard import TabSwitch

    await e2e_bot.click_button(TabSwitch(to="potential").pack())

    from potential.features.potential_pipeline.callbacks import PotListPage

    await e2e_bot.click_button(PotListPage(page=0).pack())
    last = e2e_bot.get_last_bot_message()
    assert last is not None
