"""E2E: obzvon-1 confirm gate — итог applies only on the ✅ tap."""

from __future__ import annotations

import asyncpg
import pytest

from apps.call_bot.features.trainee.callbacks import TraineeAction
from apps.call_bot.models.enums import Disposition

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]

_TG = 70_007  # matches e2e_bot user_id + seeded_trainee


async def _seed_contact(pool: asyncpg.Pool, *, status: str = "called") -> int:
    contact_id: int = await pool.fetchval(
        """INSERT INTO call_bot.contacts
               (name, status, assigned_to, noanswer_streak)
           VALUES ('Кандидатка', $1, $2, 0) RETURNING id""",
        status,
        _TG,
    )
    return contact_id


def _cd(action: str, contact_id: int, value: Disposition | None = None) -> str:
    return TraineeAction(
        action=action, contact_id=contact_id, value=value
    ).pack()


class TestConfirmGate:
    async def test_ask_writes_nothing_yes_applies(  # type: ignore[no-untyped-def]
        self, e2e_bot, seeded_trainee, test_pool: asyncpg.Pool
    ) -> None:
        del seeded_trainee
        await e2e_bot.send_message("/start")
        contact_id = await _seed_contact(test_pool)

        # Tap 1: ask — NOTHING lands in the DB (partial-flow safety)
        await e2e_bot.click_button(
            _cd("disp_ask", contact_id, Disposition.WANTS_PROGRAM)
        )
        status = await test_pool.fetchval(
            "SELECT status FROM call_bot.contacts WHERE id = $1", contact_id
        )
        assert status == "called"
        disposition = await test_pool.fetchval(
            "SELECT disposition FROM call_bot.contacts WHERE id = $1", contact_id
        )
        assert disposition is None

        # Tap 2: ✅ (the existing apply action) — итог lands
        await e2e_bot.click_button(
            _cd("disposition", contact_id, Disposition.WANTS_PROGRAM)
        )
        status = await test_pool.fetchval(
            "SELECT status FROM call_bot.contacts WHERE id = $1", contact_id
        )
        assert status == "hot"

    async def test_back_cancels_without_write(  # type: ignore[no-untyped-def]
        self, e2e_bot, seeded_trainee, test_pool: asyncpg.Pool
    ) -> None:
        del seeded_trainee
        await e2e_bot.send_message("/start")
        contact_id = await _seed_contact(test_pool)

        await e2e_bot.click_button(
            _cd("disp_ask", contact_id, Disposition.NOT_EXISTS)
        )
        await e2e_bot.click_button(_cd("disp_back", contact_id))

        # Contact NOT trashed, no итог written
        row = await test_pool.fetchrow(
            "SELECT status, disposition FROM call_bot.contacts WHERE id = $1",
            contact_id,
        )
        assert row is not None
        assert row["status"] == "called"
        assert row["disposition"] is None

    async def test_trash_ask_then_yes_trashes(  # type: ignore[no-untyped-def]
        self, e2e_bot, seeded_trainee, test_pool: asyncpg.Pool
    ) -> None:
        """The 🗑 corner of the gate: ask(NOT_EXISTS) stages nothing, then the
        🗑 apply (action="disposition") actually moves the contact to trash."""
        del seeded_trainee
        await e2e_bot.send_message("/start")
        contact_id = await _seed_contact(test_pool)

        # Tap 1: ask — still in the active set, nothing trashed
        await e2e_bot.click_button(
            _cd("disp_ask", contact_id, Disposition.NOT_EXISTS)
        )
        assert (
            await test_pool.fetchval(
                "SELECT count(*) FROM call_bot.contacts WHERE id = $1", contact_id
            )
            == 1
        )

        # Tap 2: 🗑 Да, в корзину (the existing apply action) — contact trashed
        await e2e_bot.click_button(
            _cd("disposition", contact_id, Disposition.NOT_EXISTS)
        )
        assert (
            await test_pool.fetchval(
                "SELECT count(*) FROM call_bot.contacts WHERE id = $1", contact_id
            )
            == 0
        )
        assert (
            await test_pool.fetchval(
                "SELECT count(*) FROM call_bot.contacts_trash WHERE id = $1",
                contact_id,
            )
            == 1
        )
