"""T33 / C7: a reschedule hands the surfaces to the replacement round.

Against real Postgres, because what is being proven is the SQL: both rows change
in ONE transaction and the closed round is left owning nothing. Two live sends
pointing at one message id — even briefly — is what makes a later repaint land
on the wrong girl's card.
"""

from __future__ import annotations

import asyncpg
import pytest
import pytest_asyncio

from apps.lab.repositories.lab_repo import LabRepository

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


@pytest_asyncio.fixture(loop_scope="session")
async def repo(db_pool: asyncpg.Pool) -> LabRepository:
    return LabRepository(db_pool)


async def _make_send(pool: asyncpg.Pool, **ids: int) -> int:
    send_id: int = await pool.fetchval(
        """
        INSERT INTO call_bot.lab_sends (lab_id, program, passport_file_id)
        VALUES (1, 'surrogacy', 'AgACpassport')
        RETURNING id
        """
    )
    if ids:
        await pool.execute(
            """
            UPDATE call_bot.lab_sends
            SET topic_thread_id = $2,
                board_message_id = $3,
                snapshot = jsonb_set(
                    COALESCE(snapshot, '{}'::jsonb),
                    '{header_message_id}',
                    to_jsonb($4::bigint)
                )
            WHERE id = $1
            """,
            send_id,
            ids["thread_id"],
            ids["board_message_id"],
            ids["header_message_id"],
        )
    return send_id


async def _ids(pool: asyncpg.Pool, send_id: int) -> tuple[int | None, ...]:
    row = await pool.fetchrow(
        """
        SELECT topic_thread_id, board_message_id,
               (snapshot ->> 'header_message_id')::bigint AS header_message_id
        FROM call_bot.lab_sends WHERE id = $1
        """,
        send_id,
    )
    assert row is not None
    return (
        row["topic_thread_id"],
        row["board_message_id"],
        row["header_message_id"],
    )


async def test_the_replacement_gets_every_id_and_the_old_round_keeps_none(
    repo: LabRepository, db_pool: asyncpg.Pool
) -> None:
    old = await _make_send(
        db_pool, thread_id=55, board_message_id=100, header_message_id=101
    )
    new = await _make_send(db_pool)

    await repo.adopt_surfaces(old, new)

    assert await _ids(db_pool, new) == (55, 100, 101)
    assert await _ids(db_pool, old) == (None, None, None)


async def test_the_replacements_own_snapshot_survives_the_adoption(
    repo: LabRepository, db_pool: asyncpg.Pool
) -> None:
    """Only the header key moves — the panel the new round was just seeded with
    is the whole point of it being a new round."""
    old = await _make_send(
        db_pool, thread_id=55, board_message_id=100, header_message_id=101
    )
    new = await _make_send(db_pool)
    # A literal, not a parameter: this pool carries the production JSONB codec,
    # which would encode a Python str as a JSON *string* and hand jsonb_set a
    # scalar.
    await db_pool.execute(
        """
        UPDATE call_bot.lab_sends
        SET snapshot = '{"passport_name": "KARIMOVA AZIZA", "slots": []}'::jsonb
        WHERE id = $1
        """,
        new,
    )

    await repo.adopt_surfaces(old, new)

    snapshot = await db_pool.fetchval(
        "SELECT snapshot FROM call_bot.lab_sends WHERE id = $1", new
    )
    assert snapshot["passport_name"] == "KARIMOVA AZIZA"
    assert snapshot["header_message_id"] == 101


async def test_an_old_round_with_no_surfaces_hands_over_nothing(
    repo: LabRepository, db_pool: asyncpg.Pool
) -> None:
    # A send whose card never landed (the watchman had not caught up) is
    # rescheduled: the replacement inherits nothing and posts its own.
    old = await _make_send(db_pool)
    new = await _make_send(db_pool)

    await repo.adopt_surfaces(old, new)

    assert await _ids(db_pool, new) == (None, None, None)
