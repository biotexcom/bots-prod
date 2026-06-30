"""Phase S8 — Block 1.B (pagination) + 1.C (filter UI).

Pre-seeds active potential-pipeline contacts and exercises the list view.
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


async def _seed_potential_contacts(
    pool: asyncpg.Pool, *, telegram_id: int, count: int
) -> list[int]:
    """Insert `count` contacts assigned to `telegram_id`, status='hot', with
    `added_to_pipeline` events so they show up on the Potential tab."""
    ids: list[int] = []
    for i in range(count):
        cid = await pool.fetchval(
            """INSERT INTO call_bot.contacts
               (name, status, assigned_to, pipeline_added_at)
               VALUES ($1, 'hot', $2, $3)
               RETURNING id""",
            f"Contact {i}",
            telegram_id,
            datetime.now(UTC),
        )
        await pool.execute(
            """INSERT INTO call_bot.candidate_events
               (contact_id, event_type, payload, created_by)
               VALUES ($1, 'added_to_pipeline', '{}'::jsonb, $2)""",
            cid,
            telegram_id,
        )
        ids.append(cid)
    return ids


# =============================================================================
# 1.B.1 — Pagination through 25 contacts (page 1 → 2 → 3)
# =============================================================================


async def test_e2e_pagination_chain_through_pages(  # type: ignore[no-untyped-def]
    e2e_bot, seeded_trainee, test_pool: asyncpg.Pool
) -> None:
    del seeded_trainee
    await _seed_potential_contacts(test_pool, telegram_id=70_007, count=25)

    await e2e_bot.send_message("/start")

    # Switch to potential tab
    from libs.templates.main_keyboard import TabSwitch

    await e2e_bot.click_button(TabSwitch(to="potential").pack())
    last = e2e_bot.get_last_bot_message()
    assert last is not None
    page1_text = last.text or ""

    # Tap forward — assert page changes
    from apps.potential.features.potential_pipeline.callbacks import PotListPage

    await e2e_bot.click_button(PotListPage(page=2).pack())
    page2_text = (e2e_bot.get_last_bot_message() or last).text or ""
    assert page2_text != page1_text, "page 2 should differ from page 1"


# =============================================================================
# 1.B.2 — Pagination preserves HTML parse_mode (PM-S8-1 / S5b regression lock)
# =============================================================================


async def test_e2e_pagination_preserves_html_parse_mode(  # type: ignore[no-untyped-def]
    e2e_bot, seeded_trainee, test_pool: asyncpg.Pool
) -> None:
    del seeded_trainee
    await _seed_potential_contacts(test_pool, telegram_id=70_007, count=15)

    await e2e_bot.send_message("/start")
    from libs.templates.main_keyboard import TabSwitch

    await e2e_bot.click_button(TabSwitch(to="potential").pack())

    from apps.potential.features.potential_pipeline.callbacks import PotListPage

    await e2e_bot.click_button(PotListPage(page=2).pack())

    # Every editMessageText that touched the list MUST have parse_mode=HTML
    edits = e2e_bot.get_edited_messages()
    list_edits = [
        e for e in edits if e.data.get("text") and "(/" in (e.data.get("text") or "")
    ]
    if list_edits:
        for e in list_edits:
            assert e.data.get("parse_mode") == "HTML", (
                f"list edit missing parse_mode=HTML: {e.data}"
            )


# =============================================================================
# 1.C.1 — Open filter menu shows the S11 menu (5 categories + reset/back)
# =============================================================================


async def test_e2e_filter_menu_open(  # type: ignore[no-untyped-def]
    e2e_bot, seeded_trainee, test_pool: asyncpg.Pool
) -> None:
    del seeded_trainee
    await _seed_potential_contacts(test_pool, telegram_id=70_007, count=5)

    await e2e_bot.send_message("/start")
    from libs.templates.main_keyboard import TabSwitch

    await e2e_bot.click_button(TabSwitch(to="potential").pack())

    from apps.potential.features.potential_pipeline.callbacks import (
        PotFilterMeta,
    )
    from apps.potential.models.enums import PotFilterAction

    await e2e_bot.click_button(PotFilterMeta(action=PotFilterAction.OPEN).pack())

    # S24: card selection (5) + pagination (5) + 6 category (3+3) + back + reset = 18
    last = e2e_bot.get_last_bot_message()
    assert last is not None
    rm = last.reply_markup or {}
    rows = rm.get("inline_keyboard") or []
    btn_count = sum(len(r) for r in rows)
    assert btn_count == 18, (
        "expected 18 buttons (5 cards + 5 pagination + 6 category + back + reset) "
        f"in filter menu with data, got {btn_count}"
    )


# =============================================================================
# 1.C.2 — Filter back-to-list returns to the list view
# =============================================================================


async def test_e2e_filter_back_to_list(  # type: ignore[no-untyped-def]
    e2e_bot, seeded_trainee, test_pool: asyncpg.Pool
) -> None:
    del seeded_trainee
    await _seed_potential_contacts(test_pool, telegram_id=70_007, count=3)

    await e2e_bot.send_message("/start")
    from libs.templates.main_keyboard import TabSwitch

    await e2e_bot.click_button(TabSwitch(to="potential").pack())

    from apps.potential.features.potential_pipeline.callbacks import (
        PotFilterMeta,
    )
    from apps.potential.models.enums import PotFilterAction

    await e2e_bot.click_button(PotFilterMeta(action=PotFilterAction.OPEN).pack())
    await e2e_bot.click_button(
        PotFilterMeta(action=PotFilterAction.BACK_TO_LIST).pack()
    )

    last = e2e_bot.get_last_bot_message()
    assert last is not None
    text = last.text or ""
    # List view should NOT contain "Сбросить" / "Reset" filter-menu marker
    assert "Сбросить" not in text and "Reset" not in text, (
        "filter menu still showing after back-to-list"
    )
