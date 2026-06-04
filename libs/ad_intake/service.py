"""IntakeService — the submit use case (one transaction)."""

from __future__ import annotations

import structlog

from libs.ad_intake.channel import Channel
from libs.ad_intake.models import IntakeOutcome, ManagerSeat
from libs.ad_intake.protocols import AdIntakeRepo
from libs.ad_intake.round_robin import pick_least_recently_assigned
from libs.common.phone import has_uz_number, normalize_phone

logger = structlog.get_logger(__name__)

# Statuses where a manager is actively working the contact in the potential
# pipeline — a re-application must NOT disrupt them (set source only).
_IN_WORK = frozenset({"hot", "warm", "in_program"})
# Obzvon-stage statuses → REFRESH the same row (no duplicate). 'assigned' is
# included because it is the status a freshly-created OR just-refreshed ad
# contact carries, so a second re-application must refresh again rather than
# fall through to a duplicate INSERT. 'archived' is deliberately NOT here: per
# the business spec a re-applying archived lead gets a brand-new заявка (the
# old archived row stays closed). No match at all also creates a new заявка.
_OBZVON_STAGE = frozenset({"new", "assigned", "called", "blocked"})


class IntakeService:
    __slots__ = ("_repo",)

    def __init__(self, repo: AdIntakeRepo) -> None:
        self._repo = repo

    async def submit(
        self, *, channel: Channel, telegram_id: int, name: str, age: int, phone_e164: str
    ) -> IntakeOutcome:
        """Create/refresh/keep a contact for this phone in ONE transaction."""
        phone = normalize_phone(phone_e164)  # digits, no '+'
        dialable = has_uz_number([phone])  # Phase B: only UZ numbers are dialable
        async with self._repo.acquire() as conn, conn.transaction():
            match = await self._repo.find_live_contact_by_phone_on_conn(conn, phone)

            if match is not None and match.status in _IN_WORK:
                await self._repo.set_source_on_conn(
                    conn, match.contact_id, source=channel.source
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

            seat = await self._pick_seat(conn, channel)
            assigned_to = seat.telegram_id if seat else None
            pseudonym = seat.pseudonym if seat else None

            if match is not None and match.status in _OBZVON_STAGE:
                await self._repo.refresh_ad_contact_on_conn(
                    conn, match.contact_id, source=channel.source, assigned_to=assigned_to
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
                conn,
                name=name,
                age=age,
                source=channel.source,
                assigned_to=assigned_to,
                has_uz_phone=dialable,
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

    async def _pick_seat(self, conn: object, channel: Channel) -> ManagerSeat | None:
        pool_a = await self._repo.get_ad_receiver_seats_on_conn(
            conn, pool_flag_column=channel.pool_flag_column, recency_source=channel.source
        )
        seat = pick_least_recently_assigned(pool_a)
        if seat is not None:
            return seat
        pool_b = await self._repo.get_active_seats_on_conn(
            conn, recency_source=channel.source
        )
        return pick_least_recently_assigned(pool_b)
