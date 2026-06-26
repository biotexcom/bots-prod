"""LabRepository — call_bot.lab_sends / lab_events access (asyncpg).

The DB is the source of truth for the lab board; the Telegram topic is a
disposable rendering. Multi-statement writes (row UPDATE + event INSERT) run in
one transaction so a send's status and its event log never diverge. The JSONB
codec is registered per-connection (libs/providers/infra._init_connection), so
dict payloads pass through without manual json.dumps.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

import asyncpg
import structlog

from libs.services.topic_service import FileRef
from lab.models.enums import LabEventType
from lab.models.send import LabSend

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class OverdueTopicRow:
    """A send with a live topic that is idle past the cutoff — sweep candidate."""

    id: int
    lab_id: int
    topic_thread_id: int


class LabRepository:
    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def create_send(
        self, *, lab_id: int, program: str, passport_file_id: str
    ) -> int:
        """INSERT a send (status announced) + its `announced` event, atomically."""
        async with self._pool.acquire() as conn, conn.transaction():
            send_id: int = await conn.fetchval(
                """
                INSERT INTO call_bot.lab_sends (lab_id, program, passport_file_id)
                VALUES ($1, $2, $3) RETURNING id
                """,
                lab_id,
                program,
                passport_file_id,
            )
            await self._insert_event(
                conn,
                send_id=send_id,
                event_type=LabEventType.ANNOUNCED,
                created_by=None,
            )
        logger.info("lab_send_row_created", send_id=send_id, lab_id=lab_id)
        return send_id

    async def get(self, send_id: int) -> LabSend | None:
        row = await self._pool.fetchrow(
            "SELECT * FROM call_bot.lab_sends WHERE id=$1", send_id
        )
        return LabSend.model_validate(dict(row)) if row is not None else None

    async def set_board_message_id(self, send_id: int, message_id: int) -> None:
        await self._pool.execute(
            "UPDATE call_bot.lab_sends SET board_message_id=$2 WHERE id=$1",
            send_id,
            message_id,
        )

    async def record_event(
        self,
        *,
        send_id: int,
        event_type: LabEventType,
        created_by: int | None,
        payload: dict[str, Any] | None = None,
    ) -> None:
        async with self._pool.acquire() as conn:
            await self._insert_event(
                conn,
                send_id=send_id,
                event_type=event_type,
                created_by=created_by,
                payload=payload,
            )

    async def mark_came(self, send_id: int, *, created_by: int) -> None:
        await self._transition(
            send_id, status="arrived", event=LabEventType.CAME, created_by=created_by
        )

    async def mark_no_show(self, send_id: int, *, created_by: int) -> None:
        await self._transition(
            send_id, status="no_show", event=LabEventType.NO_SHOW, created_by=created_by
        )

    async def set_topic_thread(
        self, send_id: int, thread_id: int, *, restored: bool, created_by: int
    ) -> None:
        event = LabEventType.TOPIC_RESTORED if restored else LabEventType.TOPIC_CREATED
        async with self._pool.acquire() as conn, conn.transaction():
            await conn.execute(
                "UPDATE call_bot.lab_sends "
                "SET topic_thread_id=$2, last_activity_at=now() WHERE id=$1",
                send_id,
                thread_id,
            )
            await self._insert_event(
                conn, send_id=send_id, event_type=event, created_by=created_by
            )

    async def touch_activity(self, send_id: int) -> None:
        await self._pool.execute(
            "UPDATE call_bot.lab_sends SET last_activity_at=now() WHERE id=$1", send_id
        )

    async def has_event(self, send_id: int, event_type: LabEventType) -> bool:
        return bool(
            await self._pool.fetchval(
                "SELECT EXISTS(SELECT 1 FROM call_bot.lab_events "
                "WHERE send_id=$1 AND event_type=$2)",
                send_id,
                event_type.value,
            )
        )

    async def passport_files(self, send_id: int) -> list[FileRef]:
        """Files to re-post on rebuild (LAB1: just the passport photo)."""
        row = await self._pool.fetchrow(
            "SELECT passport_file_id FROM call_bot.lab_sends WHERE id=$1", send_id
        )
        if row is None:
            return []
        return [FileRef(file_id=row["passport_file_id"], kind="photo", caption="")]

    async def overdue_topics(self, cutoff: datetime) -> list[OverdueTopicRow]:
        """Sends with a live topic, not no-show, idle since before `cutoff`."""
        rows = await self._pool.fetch(
            """
            SELECT id, lab_id, topic_thread_id
            FROM call_bot.lab_sends
            WHERE topic_thread_id IS NOT NULL
              AND status <> 'no_show'
              AND last_activity_at <= $1
            ORDER BY id
            """,
            cutoff,
        )
        return [
            OverdueTopicRow(
                id=r["id"], lab_id=r["lab_id"], topic_thread_id=r["topic_thread_id"]
            )
            for r in rows
        ]

    async def mark_topic_swept(self, send_id: int) -> None:
        """NULL the thread + append `topic_deleted` (the sweep write-port target)."""
        async with self._pool.acquire() as conn, conn.transaction():
            await conn.execute(
                "UPDATE call_bot.lab_sends SET topic_thread_id=NULL WHERE id=$1",
                send_id,
            )
            await self._insert_event(
                conn,
                send_id=send_id,
                event_type=LabEventType.TOPIC_DELETED,
                created_by=None,
            )

    async def _transition(
        self, send_id: int, *, status: str, event: LabEventType, created_by: int
    ) -> None:
        async with self._pool.acquire() as conn, conn.transaction():
            await conn.execute(
                "UPDATE call_bot.lab_sends "
                "SET status=$2, last_activity_at=now() WHERE id=$1",
                send_id,
                status,
            )
            await self._insert_event(
                conn, send_id=send_id, event_type=event, created_by=created_by
            )

    @staticmethod
    async def _insert_event(
        conn: asyncpg.Connection,
        *,
        send_id: int,
        event_type: LabEventType,
        created_by: int | None,
        payload: dict[str, Any] | None = None,
    ) -> None:
        await conn.execute(
            """
            INSERT INTO call_bot.lab_events (send_id, event_type, payload, created_by)
            VALUES ($1, $2, $3, $4)
            """,
            send_id,
            event_type.value,
            payload or {},
            created_by,
        )
