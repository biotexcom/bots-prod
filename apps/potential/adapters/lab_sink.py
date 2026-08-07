"""EventCandidateLabSink — the potential-side adapter of the reverse
`CandidateLabSink` port (1d §D-4.1).

Writes `candidate_events` rows directly (append-only, `$1` params).
Idempotency per C17: milestone events (came / no-show / collected) are
SELECT-then-skip keyed on `(contact_id, event_type, payload->>'send_id')` —
the lab poller's replay window is seconds-rare and single-process, so no
unique index is needed. Q&A pairing per C12: a lab reply resolves its
`reply_to_event_id` through the manager question's `topic_message_id`.
"""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING, Any

import asyncpg
import structlog

from apps.potential.models.enums import EventType
from apps.potential.services.doctor_dispatch import fire_dispatch
from apps.potential.services.thread_notify import ThreadNotifier
from apps.potential.services.track_state.conversation_state import (
    DEFAULT_FILE_KIND,
    ConversationPerformer,
)

if TYPE_CHECKING:
    from apps.potential.services.doctor_dispatch import DoctorDispatchService
    from apps.potential.services.mirror import MirrorService

logger = structlog.get_logger(__name__)


class EventCandidateLabSink:
    __slots__ = ("_doctor_dispatch", "_mirror", "_pool", "_threads")

    def __init__(
        self,
        pool: asyncpg.Pool,
        *,
        doctor_dispatch: DoctorDispatchService | None = None,
        threads: ThreadNotifier | None = None,
        mirror: MirrorService | None = None,
    ) -> None:
        # ф4: the conveyor dispatch trigger (C14 — default None keeps every
        # existing construction site + unit test unchanged). Change 17 adds the
        # thread notifier on the same terms — without it the lab's answer reaches
        # the manager as a badge number and nothing else.
        self._pool = pool
        self._doctor_dispatch = doctor_dispatch
        self._threads = threads
        # fix-3 §4.8: this sink is the SECOND of the three candidate_events
        # write paths — «Пришла» arrives here, so the manager's open card must
        # repaint from here too. None (unit tests) = no push.
        self._mirror = mirror

    async def _milestone_exists(
        self, contact_id: int, event_type: EventType, send_id: int
    ) -> bool:
        row = await self._pool.fetchval(
            """
            SELECT id FROM call_bot.candidate_events
            WHERE contact_id = $1 AND event_type = $2
              AND payload->>'send_id' = $3
            LIMIT 1
            """,
            contact_id,
            event_type.value,
            str(send_id),
        )
        return row is not None

    async def _append(
        self,
        *,
        contact_id: int,
        event_type: EventType,
        payload: dict[str, Any],
        created_by: int,
        send_id: int | None,
    ) -> None:
        await self._pool.execute(
            """
            INSERT INTO call_bot.candidate_events
                (contact_id, event_type, payload, created_by)
            VALUES ($1, $2, $3, $4)
            """,
            contact_id,
            event_type.value,
            payload,
            created_by,
        )
        logger.info(
            "lab_sink_event_written",
            contact_id=contact_id,
            send_id=send_id,
            event_type=event_type.value,
        )
        if self._mirror is not None:
            self._mirror.fire(contact_id, event_type.value, payload)

    async def _write_milestone(
        self,
        *,
        contact_id: int,
        event_type: EventType,
        send_id: int,
        payload: dict[str, Any],
    ) -> None:
        if await self._milestone_exists(contact_id, event_type, send_id):
            logger.info(
                "lab_sink_skipped_duplicate",
                contact_id=contact_id,
                send_id=send_id,
                event_type=event_type.value,
            )
            return
        await self._append(
            contact_id=contact_id,
            event_type=event_type,
            payload=payload,
            created_by=0,
            send_id=send_id,
        )

    async def lab_came(self, *, contact_id: int, send_id: int, came_on: date) -> None:
        await self._write_milestone(
            contact_id=contact_id,
            event_type=EventType.LAB_CAME,
            send_id=send_id,
            payload={"send_id": send_id, "came_on": came_on.isoformat()},
        )

    async def lab_no_show(
        self, *, contact_id: int, send_id: int, on_date: date
    ) -> None:
        await self._write_milestone(
            contact_id=contact_id,
            event_type=EventType.LAB_NO_SHOW,
            send_id=send_id,
            payload={"send_id": send_id, "on_date": on_date.isoformat()},
        )

    async def analysis_accepted(
        self,
        *,
        contact_id: int,
        send_id: int,
        panel_item: str,
        accepted_on: date,
    ) -> None:
        """primary-and-transition §4.1: the round's first accepted analysis.
        Fired on EVERY accept; `_write_milestone` keeps ONE row per send, so a
        first write lost to a transient failure self-heals on the next accepted
        file (grill G1). The mirror therefore fires exactly once per round."""
        await self._write_milestone(
            contact_id=contact_id,
            event_type=EventType.ANALYSIS_ACCEPTED,
            send_id=send_id,
            payload={
                "send_id": send_id,
                "panel_item": panel_item,
                "accepted_on": accepted_on.isoformat(),
            },
        )

    async def analyses_collected(
        self,
        *,
        contact_id: int,
        send_id: int,
        collected_on: date,
        deviations: list[dict[str, object]],
        composed_ru: str | None = None,
        composed_uz: str | None = None,
    ) -> None:
        payload: dict[str, object] = {
            "send_id": send_id,
            "collected_on": collected_on.isoformat(),
            "deviations": deviations,
        }
        # fix-1 F2-59: the operator's live manager-card summary (all-normal
        # panels). Additive keys — old readers ignore them (database.md §20).
        if composed_ru is not None:
            payload["composed_ru"] = composed_ru
        if composed_uz is not None:
            payload["composed_uz"] = composed_uz
        await self._write_milestone(
            contact_id=contact_id,
            event_type=EventType.ANALYSES_COLLECTED,
            send_id=send_id,
            payload=payload,
        )
        # ф4: fire the conveyor dispatch (supervised f&f, D2). Fires on the
        # duplicate-skip path too — dispatch_one is idempotent and this doubles
        # as the poller-replay retry (a cheap SELECT when already done).
        if self._doctor_dispatch is not None:
            fire_dispatch(self._doctor_dispatch, contact_id=contact_id, send_id=send_id)

    async def _blood_event_exists(self, contact_id: int, value: str) -> bool:
        # ф3 §4.5: idempotency keyed on the VALUE (not send_id) — a poller replay
        # of the same group is skipped, but a genuine re-read to a DIFFERENT group
        # is a real fact and writes a fresh audit row.
        row = await self._pool.fetchval(
            """
            SELECT id FROM call_bot.candidate_events
            WHERE contact_id = $1 AND event_type = $2
              AND payload->>'value' = $3
            LIMIT 1
            """,
            contact_id,
            EventType.BLOOD_TYPE_VERIFIED.value,
            value,
        )
        return row is not None

    async def blood_type_verified(
        self, *, contact_id: int, value: str, file_id: str
    ) -> None:
        """Overwrite contacts.blood_type + write an idempotent audit event (ф3 §4.5)."""
        # The lab is the authority (parent §4.6-8): overwrite the card's group.
        await self._pool.execute(
            "UPDATE call_bot.contacts SET blood_type = $1 WHERE id = $2",
            value,
            contact_id,
        )
        if await self._blood_event_exists(contact_id, value):
            logger.info(
                "lab_sink_skipped_duplicate",
                contact_id=contact_id,
                event_type=EventType.BLOOD_TYPE_VERIFIED.value,
            )
            return
        await self._append(
            contact_id=contact_id,
            event_type=EventType.BLOOD_TYPE_VERIFIED,
            payload={"value": value, "file_id": file_id},
            created_by=0,
            send_id=None,
        )
        logger.info("lab_sink_blood_written", contact_id=contact_id, value=value)

    async def _resolve_reply_event_id(
        self, contact_id: int, topic_message_id: int
    ) -> int | None:
        # C12: one SELECT over the contact's manager-direction messages —
        # a per-contact slice, cheap on the partner-msgs partial index.
        event_id: int | None = await self._pool.fetchval(
            """
            SELECT id FROM call_bot.candidate_events
            WHERE contact_id = $1 AND event_type = $2
              AND payload->>'direction' = 'manager'
              AND payload->>'topic_message_id' = $3
            ORDER BY id DESC
            LIMIT 1
            """,
            contact_id,
            EventType.LAB_MESSAGE.value,
            str(topic_message_id),
        )
        return event_id

    async def lab_message(
        self,
        *,
        contact_id: int,
        send_id: int | None,
        text_uz: str,
        text_ru: str,
        file_ids: list[str],
        reply_to_message_id: int | None = None,
        created_by: int = 0,
    ) -> None:
        payload: dict[str, Any] = {
            "send_id": send_id,
            "direction": "lab",
            "section": "analyses",
            "text_uz": text_uz,
            "text_ru": text_ru,
            "file_ids": file_ids,
            # fix-2 C14/C22: the lab lane, stamped at the write.
            "performer": ConversationPerformer.LAB.value,
            "file_kinds": [DEFAULT_FILE_KIND] * len(file_ids),
        }
        if reply_to_message_id is not None:
            reply_event_id = await self._resolve_reply_event_id(
                contact_id, reply_to_message_id
            )
            if reply_event_id is not None:
                payload["reply_to_event_id"] = reply_event_id
        await self._append(
            contact_id=contact_id,
            event_type=EventType.LAB_MESSAGE,
            payload=payload,
            created_by=created_by,
            send_id=send_id,
        )
        # T42 (queue §13, step C — UNWIRE, delete nothing): the manager is IN
        # the lab's Russian room now. Redrawing the conversation on his card
        # would be the same words twice, in two places, one of them a copy that
        # cannot be replied to. The EVENT above still lands — history, the
        # advisor and the reports all read it — and the shared notifier itself is
        # untouched, because the DOCTOR still draws its thread that way.

    async def lab_channel_closed(self, *, contact_id: int, send_id: int) -> None:
        """lab-one §4.3: her lab topic was swept, so the manager's [Ответить]
        would post into a room that no longer exists — strip the affordance and
        kill the round's file links. The thread HISTORY on her card stays; no
        event is written, because nothing happened to HER.

        Awaited (not fire-and-forget): the sweep's `_report_milestone` contract
        already makes it best-effort-and-loud, and the caller wants the strip
        done before it reports the topic swept.
        """
        if self._threads is None:
            return
        await self._threads.close_thread(
            contact_id=contact_id, performer=ConversationPerformer.LAB
        )
        logger.info("lab_channel_closed", contact_id=contact_id, send_id=send_id)
