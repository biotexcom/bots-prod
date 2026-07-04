"""lab_sends.contact_id FK behaviour (mig lab/004, 1c Post-work /db-audit).

lab/003 shipped the FK with NO ON DELETE action, so `move_to_trash` (which
DELETEs the contacts row) raised an FK violation for any girl already
dispatched to a lab. lab/004 rewrites it to ON DELETE SET NULL — the send row
(and the lab board) survives the trash, only the link is dropped."""

from __future__ import annotations

import asyncpg
import pytest

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
]


async def test_move_to_trash_nulls_send_link_instead_of_raising(
    db_pool: asyncpg.Pool,
) -> None:
    contact_id: int = await db_pool.fetchval(
        """
        INSERT INTO call_bot.contacts (name, status)
        VALUES ('FK Trash Girl', 'assigned')
        RETURNING id
        """
    )
    send_id: int = await db_pool.fetchval(
        """
        INSERT INTO call_bot.lab_sends
            (lab_id, program, passport_file_id, contact_id)
        VALUES (1, 'surrogate', 'F-passport', $1)
        RETURNING id
        """,
        contact_id,
    )

    # Before lab/004 this raised ForeignKeyViolationError.
    await db_pool.execute(
        "SELECT call_bot.move_to_trash($1, 'проверка FK', 1)", contact_id
    )

    remaining = await db_pool.fetchval(
        "SELECT count(*) FROM call_bot.contacts WHERE id = $1", contact_id
    )
    assert remaining == 0
    linked = await db_pool.fetchval(
        "SELECT contact_id FROM call_bot.lab_sends WHERE id = $1", send_id
    )
    assert linked is None  # the send row survives, the link is dropped
