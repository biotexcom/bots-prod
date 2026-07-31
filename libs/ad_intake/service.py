"""IntakeService — the submit use case (one transaction)."""

from __future__ import annotations

import structlog
from cachetools import TTLCache

from libs.ad_intake.channel import Channel
from libs.ad_intake.models import IntakeOutcome, ManagerSeat
from libs.ad_intake.protocols import AdIntakeRepo
from libs.ad_intake.round_robin import pick_least_recently_assigned
from libs.core.phone import has_uz_number, normalize_phone
from libs.repositories.phone_guard import lock_phone_digits

logger = structlog.get_logger(__name__)

# Statuses where a manager is actively working the contact in the potential
# pipeline — a re-application must NOT disrupt them (set source only).
_IN_WORK = frozenset({"hot", "warm", "in_program"})
# Obzvon-stage statuses → REFRESH the same row (no duplicate). 'assigned' is
# included because it is the status a freshly-created OR just-refreshed ad
# contact with a seat carries; 'new' covers a create/refresh that found an
# empty pool and was parked. Either way a second re-application refreshes
# again rather than falling through to a duplicate INSERT. 'archived' is
# deliberately NOT here: per the business spec a re-applying archived lead gets
# a brand-new заявка (the old archived row stays closed). No match at all also
# creates a new заявка.
_OBZVON_STAGE = frozenset({"new", "assigned", "called", "blocked"})


class IntakeService:
    __slots__ = ("_parked_error_throttle", "_repo")

    def __init__(self, repo: AdIntakeRepo) -> None:
        self._repo = repo
        # Rate-limits the parked ERROR to one per hour (owner decision): the
        # empty-pool anomaly must reach the error topic, but a deliberate
        # all-managers-off period must not flood it per lead. Process-local on
        # purpose — worst post-restart miss is one extra ERROR.
        self._parked_error_throttle: TTLCache[str, bool] = TTLCache(maxsize=1, ttl=3600)

    async def submit(
        self,
        *,
        channel: Channel,
        telegram_id: int | None = None,
        name: str | None,
        age: int | None,
        phone_e164: str,
        has_ad: bool,
    ) -> IntakeOutcome:
        """Create/refresh/keep/skip a contact for this phone in ONE transaction.

        ``has_ad`` is the raise signal: an EXISTING obzvon-stage / archived /
        trashed contact only moves up when ``has_ad`` is True; otherwise it is a
        deliberate no-op (``skipped``). A brand-new phone always enters
        regardless. Telegram always passes ``has_ad=True`` (a form submit is a
        deliberate signal) so its behaviour is unchanged.
        """
        phone = normalize_phone(phone_e164)  # digits, no '+'
        dialable = has_uz_number([phone])  # Phase B: only UZ numbers are dialable
        logger.info(
            "intake_submit_started",
            channel_source=channel.source,
            has_ad=has_ad,
            dialable=dialable,
            telegram_id=telegram_id,
        )
        async with self._repo.acquire() as conn, conn.transaction():
            # Serialize read→assign per the global advisory lock so two
            # concurrent webhooks see each other's recency update (round-robin
            # alternation stays correct).
            await self._repo.lock_ad_assignment_on_conn(conn)
            # THEN the per-number lock — the pinned global order (phone_guard's
            # docstring). It makes this check-then-act dedup race-safe against a
            # manual add of the same number happening at the same moment.
            await lock_phone_digits(conn, [phone])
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
                return self._completed(
                    IntakeOutcome(
                        kind="already_assigned",
                        contact_id=match.contact_id,
                        manager_pseudonym=match.assigned_pseudonym,
                    ),
                    channel=channel,
                )

            if match is not None and match.status in _OBZVON_STAGE:
                if not has_ad:
                    return self._skip(
                        match.contact_id, channel, telegram_id, from_trash=False
                    )
                seat = await self._pick_seat(conn, channel)
                assigned_to = seat.telegram_id if seat else None
                await self._repo.refresh_ad_contact_on_conn(
                    conn,
                    match.contact_id,
                    source=channel.source,
                    assigned_to=assigned_to,
                )
                logger.info(
                    "ad_lead_duplicate_resurfaced",
                    contact_id=match.contact_id,
                    assigned_to=assigned_to,
                    telegram_id=telegram_id,
                )
                if assigned_to is None:
                    # Empty pool → refresh_ad_contact_on_conn parked the row
                    # (status='new'). Emit the canonical ad_lead_parked event
                    # too, so a refresh-parked lead is counted exactly like a
                    # created-parked one (same recycle/metrics signal).
                    self._log_parked(match.contact_id, channel)
                return self._completed(
                    IntakeOutcome(
                        kind="refreshed",
                        contact_id=match.contact_id,
                        manager_pseudonym=seat.pseudonym if seat else None,
                    ),
                    channel=channel,
                )

            if match is not None:  # archived (or any other live status)
                if not has_ad:
                    return self._skip(
                        match.contact_id, channel, telegram_id, from_trash=False
                    )
                outcome = await self._create(conn, channel, name, age, dialable, phone)
                # Log AFTER the write so a resurface event always means a row was
                # actually created (a rolled-back _create raises before this).
                logger.info(
                    "ad_lead_archived_resurfaced",
                    contact_id=match.contact_id,
                    telegram_id=telegram_id,
                )
                return self._completed(outcome, channel=channel)

            # No live match — check trash by phone (E4).
            trashed_id = await self._repo.find_trashed_contact_by_phone_on_conn(
                conn, phone
            )
            if trashed_id is not None and not has_ad:
                return self._skip(trashed_id, channel, telegram_id, from_trash=True)
            if trashed_id is not None:
                logger.info(
                    "ad_lead_trash_resurfaced",
                    trashed_contact_id=trashed_id,
                    telegram_id=telegram_id,
                )

            return self._completed(
                await self._create(conn, channel, name, age, dialable, phone),
                channel=channel,
            )

    def _skip(
        self,
        contact_id: int,
        channel: Channel,
        telegram_id: int | None,
        *,
        from_trash: bool,
    ) -> IntakeOutcome:
        logger.info(
            "ad_lead_skipped_no_signal",
            contact_id=contact_id,
            channel_source=channel.source,
            from_trash=from_trash,
            telegram_id=telegram_id,
        )
        outcome = IntakeOutcome(
            kind="skipped", contact_id=contact_id, manager_pseudonym=None
        )
        return self._completed(outcome, channel=channel)

    def _completed(self, outcome: IntakeOutcome, *, channel: Channel) -> IntakeOutcome:
        logger.info(
            "intake_submit_completed",
            kind=outcome.kind,
            contact_id=outcome.contact_id,
            channel_source=channel.source,
        )
        return outcome

    async def _create(
        self,
        conn: object,
        channel: Channel,
        name: str | None,
        age: int | None,
        dialable: bool,
        phone: str,
    ) -> IntakeOutcome:
        seat = await self._pick_seat(conn, channel)
        assigned_to = seat.telegram_id if seat else None
        contact_id = await self._repo.create_ad_contact_on_conn(
            conn,
            name=name,
            age=age,
            source=channel.source,
            assigned_to=assigned_to,
            has_uz_phone=dialable,
        )
        await self._repo.replace_primary_phone_on_conn(conn, contact_id, phone=phone)
        if assigned_to is not None:
            logger.info(
                "round_robin_assigned", contact_id=contact_id, manager_id=assigned_to
            )
        else:
            self._log_parked(contact_id, channel)
        return IntakeOutcome(
            kind="created",
            contact_id=contact_id,
            manager_pseudonym=seat.pseudonym if seat else None,
        )

    def _log_parked(self, contact_id: int, channel: Channel) -> None:
        # Pool empty (no ACTIVE manager carries the channel's flag) → parked
        # (status='new', assigned_to NULL) until a pool manager's priority batch
        # build drains it. The 10-cap never gates intake (AD4). With the pool-B
        # fallback gone, an empty pool is a config anomaly that silently piles
        # up leads (the 2026-06-10 invisible-ad-leads incident class) — it must
        # reach the error topic, but at most ONCE PER HOUR; every further
        # parked lead within the hour logs at INFO (100% capture stays intact).
        throttled = "sent" in self._parked_error_throttle
        self._parked_error_throttle["sent"] = True
        log = logger.info if throttled else logger.error
        log(
            "ad_lead_parked",
            contact_id=contact_id,
            source=channel.source,
            reason="no_active_receiver",
        )

    async def _pick_seat(self, conn: object, channel: Channel) -> ManagerSeat | None:
        """AD4: single-tier — the channel's pool only, cap ignored (decisions 1-3)."""
        pool = await self._repo.get_ad_receiver_seats_on_conn(
            conn,
            pool_flag_column=channel.pool_flag_column,
            recency_source=channel.source,
        )
        return pick_least_recently_assigned(pool)
