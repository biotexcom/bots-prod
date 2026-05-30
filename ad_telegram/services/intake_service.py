"""IntakeService — the submit use case (one transaction)."""

from __future__ import annotations

import structlog

from ad_telegram.models.intake import IntakeOutcome, ManagerSeat
from ad_telegram.services.protocols import AdIntakeRepo
from ad_telegram.services.round_robin import pick_least_recently_assigned
from libs.common.ad_sources import TELEGRAM_AD
from libs.common.phone import normalize_phone

logger = structlog.get_logger(__name__)

_OBZVON_STAGE = frozenset({"new", "called", "blocked"})
_IN_WORK = frozenset({"hot", "warm", "in_program"})


class IntakeService:
    __slots__ = ("_repo",)

    def __init__(self, repo: AdIntakeRepo) -> None:
        self._repo = repo

    async def submit(
        self, *, telegram_id: int, name: str, age: int, phone_e164: str
    ) -> IntakeOutcome:
        """Create/refresh/keep a contact for this phone in ONE transaction."""
        phone = normalize_phone(phone_e164)  # digits, no '+'
        async with self._repo.acquire() as conn, conn.transaction():
            match = await self._repo.find_live_contact_by_phone_on_conn(conn, phone)

            if match is not None and match.status in _IN_WORK:
                await self._repo.set_source_on_conn(
                    conn, match.contact_id, source=TELEGRAM_AD
                )
                logger.info(
                    "ad_lead_reapplied_assigned",
                    contact_id=match.contact_id,
                    telegram_id=telegram_id,
                )
                return IntakeOutcome(
                    kind="already_assigned",
                    contact_id=match.contact_id,
                    manager_pseudonym=match.assigned_pseudonym,
                )

            seat = await self._pick_seat(conn)
            assigned_to = seat.telegram_id if seat else None
            pseudonym = seat.pseudonym if seat else None

            if match is not None and match.status in _OBZVON_STAGE:
                await self._repo.refresh_ad_contact_on_conn(
                    conn, match.contact_id, source=TELEGRAM_AD, assigned_to=assigned_to
                )
                logger.info(
                    "ad_lead_duplicate_resurfaced",
                    contact_id=match.contact_id,
                    assigned_to=assigned_to,
                    telegram_id=telegram_id,
                )
                return IntakeOutcome(
                    kind="refreshed",
                    contact_id=match.contact_id,
                    manager_pseudonym=pseudonym,
                )

            contact_id = await self._repo.create_ad_contact_on_conn(
                conn, name=name, age=age, source=TELEGRAM_AD, assigned_to=assigned_to
            )
            await self._repo.replace_primary_phone_on_conn(
                conn, contact_id, phone=phone
            )
            if assigned_to is not None:
                logger.info(
                    "round_robin_assigned",
                    contact_id=contact_id,
                    manager_id=assigned_to,
                )
            return IntakeOutcome(
                kind="created", contact_id=contact_id, manager_pseudonym=pseudonym
            )

    async def _pick_seat(self, conn: object) -> ManagerSeat | None:
        pool_a = await self._repo.get_ad_receiver_seats_on_conn(conn)  # type: ignore[arg-type]
        seat = pick_least_recently_assigned(pool_a)
        if seat is not None:
            return seat
        pool_b = await self._repo.get_active_seats_on_conn(conn)  # type: ignore[arg-type]
        return pick_least_recently_assigned(pool_b)
