"""E2E — the instant mirror, lab→manager half (fix-3 §4.8 residual proof).

The receive-loop E2E proves the fold renders a lab fact AFTER the manager
clicks. This module proves the missing half: the manager's ALREADY-OPEN card
repaints with NO action from her — the lab sink's write fires the real
`MirrorService` resolved from the production container, and the edit lands on
the mock Telegram server. The sink is resolved from the CONTAINER (not built
by hand) so the test also proves the harness wiring the mirror rides on.
"""

from __future__ import annotations

from datetime import date

import asyncpg
import pytest

from apps.potential.features.potential_pipeline.callbacks import PotListOpen
from apps.potential.features.potential_pipeline.render.main_card import (
    drain_pending_card_renders,
)
from apps.potential.models.enums import EventType
from apps.potential.repositories.candidate_events_repo import (
    CandidateEventsRepository,
)
from apps.potential.services.mirror import drain_pending_mirror_pushes
from db.migrate import run_migrations
from libs.lab_link import CandidateLabSink
from libs.templates.main_keyboard import TabSwitch

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]

_TID = 70_007  # = e2e_bot user_id (the harness's fixed trainee)


async def _seed_dispatched_girl(pool: asyncpg.Pool) -> tuple[int, int]:
    """A girl with an active dispatch: SENT_TO_LAB event + lab_sends row."""
    from tests.conftest import create_test_contact_pg

    contact = await create_test_contact_pg(pool, name="Зеркало E2E")
    await pool.execute(
        "UPDATE call_bot.contacts SET status = 'hot', assigned_to = $1, "
        "pipeline_added_at = now() WHERE id = $2",
        _TID,
        contact.id,
    )
    repo = CandidateEventsRepository(pool)
    await repo.append(
        contact_id=contact.id,
        event_type=EventType.ADDED_TO_PIPELINE,
        payload={},
        created_by=_TID,
    )
    send_id: int = await pool.fetchval(
        """
        INSERT INTO call_bot.lab_sends
            (lab_id, program, passport_file_id, status, contact_id)
        VALUES (1, 'surrogate', 'tg-pass', 'announced', $1)
        RETURNING id
        """,
        contact.id,
    )
    await repo.append(
        contact_id=contact.id,
        event_type=EventType.SENT_TO_LAB,
        payload={
            "send_id": send_id,
            "lab_id": 1,
            "program": "surrogate",
            "appointment_date": "2026-07-10",
            "full_ru": "сдаёт на суррогатство",
            "full_uz": "",
        },
        created_by=_TID,
    )
    return contact.id, send_id


async def test_lab_came_repaints_the_open_card_without_a_press(  # type: ignore[no-untyped-def]
    e2e_bot,
    seeded_trainee,
    test_pool: asyncpg.Pool,
) -> None:
    del seeded_trainee
    await run_migrations(test_pool)
    contact_id, send_id = await _seed_dispatched_girl(test_pool)

    await e2e_bot.send_message("/start")
    await e2e_bot.click_button(TabSwitch(to="potential").pack())
    await e2e_bot.click_button(PotListOpen(contact_id=contact_id).pack())
    card_before: str = e2e_bot.get_bot_messages()[-1].text or ""
    assert "🔵" not in card_before, card_before  # she has not come yet

    # The lab presses «Пришла» — through the CONTAINER's sink, the same path
    # the production poller writes through. The manager touches nothing.
    container = e2e_bot.dispatcher["dishka_container"]
    sink = await container.get(CandidateLabSink)
    await sink.lab_came(
        contact_id=contact_id, send_id=send_id, came_on=date(2026, 7, 10)
    )
    await drain_pending_mirror_pushes()
    await drain_pending_card_renders()

    card_after: str = e2e_bot.get_bot_messages()[-1].text or ""
    assert "🔵" in card_after, card_after  # repainted in place — no press
    assert card_after != card_before


async def test_a_manager_reading_another_girl_is_left_alone(  # type: ignore[no-untyped-def]
    e2e_bot,
    seeded_trainee,
    test_pool: asyncpg.Pool,
) -> None:
    """The mirror's quietness, scenario-level: an event for girl A never
    repaints girl B's open card."""
    del seeded_trainee
    await run_migrations(test_pool)
    girl_a, send_a = await _seed_dispatched_girl(test_pool)
    girl_b, _ = await _seed_dispatched_girl(test_pool)

    await e2e_bot.send_message("/start")
    await e2e_bot.click_button(TabSwitch(to="potential").pack())
    await e2e_bot.click_button(PotListOpen(contact_id=girl_b).pack())
    card_b_before: str = e2e_bot.get_bot_messages()[-1].text or ""

    container = e2e_bot.dispatcher["dishka_container"]
    sink = await container.get(CandidateLabSink)
    await sink.lab_came(contact_id=girl_a, send_id=send_a, came_on=date(2026, 7, 10))
    await drain_pending_mirror_pushes()
    await drain_pending_card_renders()

    card_b_after: str = e2e_bot.get_bot_messages()[-1].text or ""
    assert card_b_after == card_b_before  # girl B's screen never flinched
