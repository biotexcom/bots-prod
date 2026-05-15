"""DifService — transactional writes for Track D (DIF + Flight) events."""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING, Any

import asyncpg
import structlog

from potential.errors import DifEventAlreadyExists, DifWriteError
from potential.models.enums import EventType, ReasonCode

if TYPE_CHECKING:
    from call_bot.repositories.protocols import ContactInProgramWriter
    from potential.repositories.candidate_events_repo import (
        CandidateEventsRepository,
    )

logger = structlog.get_logger(__name__)


class DifService:
    __slots__ = ("_contacts", "_events", "_pool")

    def __init__(
        self,
        *,
        pool: asyncpg.Pool,
        events: CandidateEventsRepository,
        contacts: ContactInProgramWriter,
    ) -> None:
        self._pool = pool
        self._events = events
        self._contacts = contacts

    async def mark_dif_skipped(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        short_ru: str,
        short_uz: str,
        original_lang: str,
        normalized_by_llm: bool,
        skip_date: date | None = None,
        full_ru: str = "",
        full_uz: str = "",
    ) -> int:
        payload: dict[str, object] = {
            "short_ru": short_ru,
            "short_uz": short_uz,
            "full_ru": full_ru or short_ru,
            "full_uz": full_uz or short_uz,
            "original_lang": original_lang,
            "normalized_by_llm": normalized_by_llm,
        }
        if skip_date is not None:
            payload["skip_date"] = skip_date.isoformat()
        eid = await self._events.append(
            contact_id=contact_id,
            event_type=EventType.DIF_SKIPPED,
            payload=payload,
            created_by=telegram_id,
        )
        logger.info(
            "dif_skipped",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
        )
        return eid

    async def reschedule_dif(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        new_date: date,
        short_ru: str = "",
        short_uz: str = "",
        full_ru: str = "",
        full_uz: str = "",
    ) -> int:
        payload: dict[str, Any] = {"new_date": new_date.isoformat()}
        if short_ru:
            payload["short_ru"] = short_ru
            payload["short_uz"] = short_uz
            payload["full_ru"] = full_ru or short_ru
            payload["full_uz"] = full_uz or short_uz
        eid = await self._events.append(
            contact_id=contact_id,
            event_type=EventType.DIF_RESCHEDULED,
            payload=payload,
            created_by=telegram_id,
        )
        logger.info(
            "dif_rescheduled",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
            new_date=new_date.isoformat(),
        )
        return eid

    async def mark_not_flown(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        short_ru: str,
        short_uz: str,
        original_lang: str,
        normalized_by_llm: bool,
        not_flown_date: date | None = None,
        full_ru: str = "",
        full_uz: str = "",
    ) -> int:
        payload: dict[str, object] = {
            "short_ru": short_ru,
            "short_uz": short_uz,
            "full_ru": full_ru or short_ru,
            "full_uz": full_uz or short_uz,
            "original_lang": original_lang,
            "normalized_by_llm": normalized_by_llm,
        }
        if not_flown_date is not None:
            payload["not_flown_date"] = not_flown_date.isoformat()
        eid = await self._events.append(
            contact_id=contact_id,
            event_type=EventType.NOT_FLOWN,
            payload=payload,
            created_by=telegram_id,
        )
        logger.info(
            "not_flown",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
        )
        return eid

    async def reschedule_flight(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        new_date: date,
        short_ru: str = "",
        short_uz: str = "",
        full_ru: str = "",
        full_uz: str = "",
    ) -> int:
        payload: dict[str, Any] = {"new_date": new_date.isoformat()}
        if short_ru:
            payload["short_ru"] = short_ru
            payload["short_uz"] = short_uz
            payload["full_ru"] = full_ru or short_ru
            payload["full_uz"] = full_uz or short_uz
        eid = await self._events.append(
            contact_id=contact_id,
            event_type=EventType.FLIGHT_RESCHEDULED,
            payload=payload,
            created_by=telegram_id,
        )
        logger.info(
            "flight_rescheduled",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
            new_date=new_date.isoformat(),
        )
        return eid

    async def mark_dif_injected(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        dif_date: date,
        previous_coke_event_id: int | None,
    ) -> int:
        payload: dict[str, Any] = {"date": dif_date.isoformat()}
        logger.info(
            "dif_injected_txn_started",
            contact_id=contact_id,
            telegram_id=telegram_id,
            auto_stop_coke=previous_coke_event_id is not None,
        )
        try:
            async with self._pool.acquire() as conn, conn.transaction():
                eid = await self._events.append_on_conn(
                    conn,
                    contact_id=contact_id,
                    event_type=EventType.DIF_INJECTED,
                    payload=payload,
                    created_by=telegram_id,
                )
                if previous_coke_event_id is not None:
                    await self._events.append_on_conn(
                        conn,
                        contact_id=contact_id,
                        event_type=EventType.ACTION_CANCELLED,
                        payload={
                            "reason_code": ReasonCode.STOPPED_COKE.value,
                            "stop_date": dif_date.isoformat(),
                            "previous_event_id": previous_coke_event_id,
                            "auto_trigger": "dif_injected",
                        },
                        created_by=telegram_id,
                    )
        except asyncpg.UniqueViolationError as e:
            logger.info(
                "dif_injected_already_exists",
                contact_id=contact_id,
                telegram_id=telegram_id,
            )
            raise DifEventAlreadyExists(
                f"dif_injected already exists for contact_id={contact_id}",
            ) from e
        except (asyncpg.PostgresError, asyncpg.InterfaceError) as e:
            raise DifWriteError(
                f"dif_injected txn failed: {e!s}",
            ) from e

        logger.info(
            "dif_injected_txn_committed",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
        )
        return eid

    async def mark_flown(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        flight_date: date,
        previous_coke_event_id: int | None,
    ) -> int:
        payload: dict[str, Any] = {"date": flight_date.isoformat()}
        logger.info(
            "flown_txn_started",
            contact_id=contact_id,
            telegram_id=telegram_id,
            auto_stop_coke=previous_coke_event_id is not None,
        )
        try:
            async with self._pool.acquire() as conn, conn.transaction():
                eid = await self._events.append_on_conn(
                    conn,
                    contact_id=contact_id,
                    event_type=EventType.FLOWN,
                    payload=payload,
                    created_by=telegram_id,
                )
                if previous_coke_event_id is not None:
                    await self._events.append_on_conn(
                        conn,
                        contact_id=contact_id,
                        event_type=EventType.ACTION_CANCELLED,
                        payload={
                            "reason_code": ReasonCode.STOPPED_COKE.value,
                            "stop_date": flight_date.isoformat(),
                            "previous_event_id": previous_coke_event_id,
                            "auto_trigger": "flown",
                        },
                        created_by=telegram_id,
                    )
                await self._contacts.mark_in_program_on_conn(conn, contact_id)
        except asyncpg.UniqueViolationError as e:
            logger.info(
                "flown_already_exists",
                contact_id=contact_id,
                telegram_id=telegram_id,
            )
            raise DifEventAlreadyExists(
                f"flown already exists for contact_id={contact_id}",
            ) from e
        except (asyncpg.PostgresError, asyncpg.InterfaceError) as e:
            raise DifWriteError(
                f"flown txn failed: {e!s}",
            ) from e

        logger.info(
            "flown_txn_committed",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
        )
        return eid
