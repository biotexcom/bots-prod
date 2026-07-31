"""Contact repository — data access for call_bot.contacts via asyncpg."""

from __future__ import annotations

from datetime import date

import asyncpg
import structlog

from apps.call_bot.errors import ContactNotFoundError
from apps.call_bot.models.contact import Contact
from libs.core.ad_sources import AD_SOURCES, is_ad_source

logger = structlog.get_logger(__name__)


class ContactRepository:
    """asyncpg wrapper for call_bot.contacts table."""

    __slots__ = ("_pool",)

    _ALLOWED_COLUMNS: frozenset[str] = frozenset(
        {
            "name",
            "city",
            "age",
            "height",
            "weight",
            "children_count",
            "cesarean_count",
            "blood_type",
            "status",
            "disposition",
            "disposition_at",
            "disposition_by",
            "noanswer_streak",
            "assigned_to",
            "assigned_at",
            "last_call_status",
            "last_call_cause",
            "has_uz_phone",
        }
    )

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def get_by_id(self, contact_id: int) -> Contact:
        row = await self._pool.fetchrow(
            "SELECT * FROM call_bot.contacts WHERE id = $1",
            contact_id,
        )
        if row is None:
            raise ContactNotFoundError(contact_id=contact_id)
        logger.debug("contact_fetched", contact_id=contact_id)
        return Contact.model_validate(dict(row))

    async def get_by_id_any(self, contact_id: int) -> Contact | None:
        """Fetch a contact from `contacts` first, fall back to `contacts_trash`.

        Phase S6 Phase 0: ids are preserved across the trash boundary, so a
        single id resolves a contact in either table. After migration 012
        `contacts_trash.id` is NON-UNIQUE (the same contact number may have
        several archival rows — archive is an append-only journal), so the
        trash fallback deliberately returns the NEWEST archival via
        `ORDER BY trashed_at DESC, trash_id DESC LIMIT 1` (the surrogate
        `trash_id` is the deterministic tie-break when timestamps are equal).
        The trash table has fewer columns than `contacts` — missing fields are
        filled with safe defaults that match the post-archive intent
        (status='archived', no assignment, no streak, timestamps fall back to
        `trashed_at`). Returns None when the id exists in neither table.
        """
        live_row = await self._pool.fetchrow(
            "SELECT * FROM call_bot.contacts WHERE id = $1",
            contact_id,
        )
        if live_row is not None:
            logger.debug("contact_fetched_live", contact_id=contact_id)
            return Contact.model_validate(dict(live_row))

        trash_row = await self._pool.fetchrow(
            """SELECT
                   id, name, city, age, height, weight,
                   children_count, cesarean_count, blood_type,
                   last_call_status, trashed_at
               FROM call_bot.contacts_trash
               WHERE id = $1
               ORDER BY trashed_at DESC, trash_id DESC
               LIMIT 1""",
            contact_id,
        )
        if trash_row is None:
            logger.debug("contact_fetched_missing", contact_id=contact_id)
            return None

        data = dict(trash_row)
        trashed_at = data.pop("trashed_at")
        # Fill the columns Contact requires but contacts_trash doesn't store.
        # `created_at`/`updated_at` are NOT NULL on the model — fall back to
        # `trashed_at`, which is the closest meaningful timestamp we have.
        data.update(
            status="archived",
            assigned_to=None,
            assigned_at=None,
            disposition=None,
            disposition_at=None,
            disposition_by=None,
            noanswer_streak=0,
            created_at=trashed_at,
            updated_at=trashed_at,
        )
        logger.debug("contact_fetched_trash", contact_id=contact_id)
        return Contact.model_validate(data)

    async def assign_batch(
        self,
        telegram_id: int,
        count: int,
        after_id: int = 0,
    ) -> list[Contact]:
        # AD4 gate (b): fresh ad leads never enter the normal step; the source
        # list rides along from AD_SOURCES (single registry, no SQL drift).
        rows = await self._pool.fetch(
            "SELECT * FROM call_bot.assign_batch($1, $2, $3, $4::text[])",
            telegram_id,
            count,
            after_id,
            list(AD_SOURCES),
        )
        logger.info(
            "batch_assigned",
            telegram_id=telegram_id,
            count=len(rows),
            after_id=after_id,
        )
        return [Contact.model_validate(dict(r)) for r in rows]

    async def assign_priority_batch(
        self,
        telegram_id: int,
        count: int,
        sources: frozenset[str],
    ) -> list[Contact]:
        # AD4 gate (a): the caller (BatchService) passes only the sources the
        # manager's pool flags cover — never the full AD_SOURCES blindly.
        rows = await self._pool.fetch(
            "SELECT * FROM call_bot.assign_priority_batch($1, $2, $3::text[])",
            telegram_id,
            count,
            sorted(sources),
        )
        logger.info(
            "ad_priority_picked",
            telegram_id=telegram_id,
            count=len(rows),
        )
        return [Contact.model_validate(dict(r)) for r in rows]

    async def mark_called(
        self,
        contact_id: int,
        last_call_status: str,
        *,
        cause: int | None = None,
    ) -> None:
        row = await self._pool.fetchrow(
            """UPDATE call_bot.contacts AS c
               SET status = 'called',
                   last_call_status = $1,
                   last_call_cause = $2,
                   ad_first_called_at = COALESCE(c.ad_first_called_at, now())
               WHERE c.id = $3
               RETURNING (c.ad_first_called_at = now()) AS first_touch, c.source""",
            last_call_status,
            cause,
            contact_id,
        )
        if row is not None and row["first_touch"] and is_ad_source(row["source"]):
            logger.info("ad_first_call_recorded", contact_id=contact_id)
        logger.debug(
            "contact_marked_called",
            contact_id=contact_id,
            status=last_call_status,
            cause=cause,
        )

    async def mark_called_batch(
        self,
        updates: list[tuple[int, str, int | None]],
    ) -> None:
        if not updates:
            return
        ids, statuses, causes = zip(*updates, strict=True)
        await self._pool.execute(
            "SELECT call_bot.mark_called_batch("
            "$1::bigint[], $2::text[], $3::integer[])",
            list(ids),
            list(statuses),
            list(causes),
        )
        logger.debug("contacts_marked_called_batch", count=len(updates))

    async def get_assigned_ids(self, telegram_id: int) -> list[int]:
        rows = await self._pool.fetch(
            """SELECT id FROM call_bot.contacts
               WHERE assigned_to = $1 AND status = 'assigned'
               ORDER BY id""",
            telegram_id,
        )
        return [row["id"] for row in rows]

    async def get_assigned_contacts(self, telegram_id: int) -> list[Contact]:
        rows = await self._pool.fetch(
            """SELECT * FROM call_bot.contacts
               WHERE assigned_to = $1 AND status = 'assigned'
               ORDER BY id""",
            telegram_id,
        )
        logger.debug(
            "assigned_contacts_fetched",
            telegram_id=telegram_id,
            count=len(rows),
        )
        return [Contact.model_validate(dict(r)) for r in rows]

    async def release_assigned(self, telegram_id: int) -> int:
        rows = await self._pool.fetch(
            """UPDATE call_bot.contacts
               SET status = 'new', assigned_to = NULL, assigned_at = NULL
               WHERE assigned_to = $1 AND status = 'assigned'
               RETURNING id""",
            telegram_id,
        )
        count = len(rows)
        logger.info("contacts_released", telegram_id=telegram_id, count=count)
        return count

    async def count_all(self) -> int:
        count: int = await self._pool.fetchval(
            "SELECT count(*) FROM call_bot.contacts",
        )
        logger.debug("contacts_counted", count=count)
        return count

    async def get_id_at_offset(self, offset: int) -> int:
        row = await self._pool.fetchrow(
            "SELECT id FROM call_bot.contacts ORDER BY id LIMIT 1 OFFSET $1",
            offset,
        )
        if row is None:
            return 0
        logger.debug("contact_id_at_offset", offset=offset)
        return int(row["id"])

    async def apply_disposition(
        self,
        contact_id: int,
        *,
        status: str,
        disposition: str,
        disposition_by: int,
        increment_streak: bool = False,
        reset_streak: bool = False,
    ) -> int:
        streak = await self._pool.fetchval(
            "SELECT call_bot.apply_disposition($1, $2, $3, $4, $5, $6)",
            contact_id,
            status,
            disposition,
            disposition_by,
            increment_streak,
            reset_streak,
        )
        logger.info(
            "disposition_applied",
            contact_id=contact_id,
            status=status,
            disposition=disposition,
            streak=streak,
        )
        if not isinstance(streak, int):
            logger.error(
                "apply_disposition_unexpected_return",
                contact_id=contact_id,
                streak_value=streak,
                streak_type=type(streak).__name__,
            )
            return 0
        return streak

    async def apply_disposition_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
        *,
        status: str,
        disposition: str,
        disposition_by: int,
        increment_streak: bool = False,
        reset_streak: bool = False,
    ) -> int:
        """`apply_disposition` RPC on a caller-supplied connection.

        Joins the status/disposition write to the pipeline-entry transaction.
        Errors propagate so the enclosing `conn.transaction()` rolls back; the
        service translates at the outer boundary (never caught here).
        """
        streak = await conn.fetchval(
            "SELECT call_bot.apply_disposition($1, $2, $3, $4, $5, $6)",
            contact_id,
            status,
            disposition,
            disposition_by,
            increment_streak,
            reset_streak,
        )
        if not isinstance(streak, int):
            logger.error(
                "apply_disposition_on_conn_unexpected_return",
                contact_id=contact_id,
                streak_type=type(streak).__name__,
            )
            return 0
        logger.debug(
            "disposition_applied_on_conn",
            contact_id=contact_id,
            status=status,
            disposition=disposition,
        )
        return streak

    async def set_pipeline_added_at_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
    ) -> None:
        """Stamp `pipeline_added_at = now()` inside the caller's transaction.

        The «Потенциальные» list filters on this marker; pairing it with the
        `added_to_pipeline` event in one txn is the whole point of the phase.
        """
        await conn.execute(
            "UPDATE call_bot.contacts SET pipeline_added_at = now() WHERE id = $1",
            contact_id,
        )
        logger.debug("pipeline_added_at_set", contact_id=contact_id)

    async def move_to_trash(
        self,
        contact_id: int,
        *,
        trash_reason: str,
        trashed_by: int,
    ) -> None:
        await self._pool.execute(
            "SELECT call_bot.move_to_trash($1, $2, $3)",
            contact_id,
            trash_reason,
            trashed_by,
        )
        logger.info("contact_trashed", contact_id=contact_id, reason=trash_reason)

    async def update_fields(self, contact_id: int, fields: dict[str, object]) -> None:
        bad = fields.keys() - self._ALLOWED_COLUMNS
        if bad:
            logger.error("forbidden_columns_rejected", bad=bad)
            msg = f"Forbidden columns: {bad}"
            raise ValueError(msg)
        cols = list(fields.keys())
        vals = list(fields.values())
        set_clause = ", ".join(f"{c} = ${i + 1}" for i, c in enumerate(cols))
        await self._pool.execute(
            f"UPDATE call_bot.contacts SET {set_clause} WHERE id = ${len(cols) + 1}",
            *vals,
            contact_id,
        )
        logger.debug("contact_fields_updated", contact_id=contact_id, fields=cols)

    async def mark_in_program_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
    ) -> None:
        """Set status='in_program' + in_program_at=now() inside an open txn.

        Phase S6 Phase 6: services pass the live connection so the UPDATE runs
        atomically with the `contact_joined_program` event INSERT. The caller
        owns transaction lifecycle; this helper does NOT manage it.

        Errors propagate (`asyncpg.PostgresError`) so the enclosing
        `conn.transaction()` rolls back. The service translates to
        `FinaleWriteError` at the outer boundary (try-except finding H3 —
        services NEVER catch `asyncpg.PostgresError` inside the txn body).
        """
        await conn.execute(
            """UPDATE call_bot.contacts
               SET status = 'in_program',
                   in_program_at = now()
               WHERE id = $1""",
            contact_id,
        )
        logger.debug(
            "contact_marked_in_program",
            contact_id=contact_id,
        )

    async def mark_archived_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
    ) -> None:
        """Set status='archived' inside an open txn.

        Phase S6 Phase 8: ArchiveService runs the event INSERT, this status
        flip, and the trash-table copy atomically. No `archived_at` column on
        `contacts` (per plan §0 NO-list — finalization timestamp is derived
        from `candidate_events.created_at` via `compute_finality`); the row
        is then deleted by `move_to_trash_on_conn` in the same transaction.

        Errors propagate (`asyncpg.PostgresError`) so the enclosing
        `conn.transaction()` rolls back. The service translates to
        `ArchiveWriteError` at the outer boundary.
        """
        await conn.execute(
            """UPDATE call_bot.contacts
               SET status = 'archived'
               WHERE id = $1""",
            contact_id,
        )
        logger.debug(
            "contact_marked_archived_on_conn",
            contact_id=contact_id,
        )

    async def move_to_trash_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
        *,
        reason: str,
        by: int,
    ) -> None:
        """Invoke `call_bot.move_to_trash` RPC on a caller-supplied connection.

        Phase S6 Phase 8: ArchiveService composes this with the event INSERT
        and `mark_archived_on_conn` inside one transaction so the candidate
        history (preserved id per migration 005, no CASCADE on
        `candidate_events.contact_id`) and the trash-table copy commit
        together.

        Errors propagate (`asyncpg.PostgresError`) so the enclosing
        `conn.transaction()` rolls back. The service translates to
        `ArchiveWriteError` at the outer boundary.
        """
        await conn.execute(
            "SELECT call_bot.move_to_trash($1, $2, $3)",
            contact_id,
            reason,
            by,
        )
        logger.info(
            "contact_trashed_on_conn",
            contact_id=contact_id,
            reason=reason,
        )

    async def return_to_queue_fields_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
        *,
        status: str,
        available_from: date,
    ) -> None:
        """Reset assignment + status + available_from inside an open transaction.

        Phase S6 Phase 9: services pass the live connection so the UPDATE runs
        atomically with the `contact_returned_to_queue` event INSERT. The
        caller owns transaction lifecycle; this helper does NOT manage it.

        Resets `assigned_at` to NULL alongside `assigned_to` (postgres finding
        CRITICAL#3 — leaving assigned_at populated would leak stale ownership
        timestamps after the contact is back in the obzvon queue).

        Errors propagate (`asyncpg.PostgresError`) so the enclosing
        `conn.transaction()` rolls back. The service translates to
        `CallbackQueueWriteError` at the outer boundary.
        """
        await conn.execute(
            """UPDATE call_bot.contacts
               SET status = $2,
                   assigned_to = NULL,
                   assigned_at = NULL,
                   available_from = $3
               WHERE id = $1""",
            contact_id,
            status,
            available_from,
        )
        logger.debug(
            "contact_return_to_queue_fields_set",
            contact_id=contact_id,
            new_status=status,
            available_from_iso=available_from.isoformat(),
        )

    async def create_contact_on_conn(  # noqa: PLR0913
        self,
        conn: asyncpg.Connection,
        *,
        name: str,
        telegram_id: int,
        city: str | None = None,
        age: int | None = None,
        height: int | None = None,
        weight: int | None = None,
        children_count: int | None = None,
        cesarean_count: int | None = None,
        blood_type: str | None = None,
        has_uz_phone: bool,
    ) -> int:
        """Create a manually-added candidate inside the caller's transaction.

        Lands as `hot` / `manually_added` so it belongs to «Потенциальные»,
        not the обзвон queue. `pipeline_added_at` is left NULL here — the
        marker is owned solely by `PipelineEntryService.record_on_conn`, which
        runs in the SAME transaction (single (event + marker) owner).
        `has_uz_phone` is the derived dialability flag (Phase B) — only a
        contact with an Uzbek number ever enters обзвон.
        """
        contact_id: int = await conn.fetchval(
            """INSERT INTO call_bot.contacts
               (name, city, age, height, weight, children_count,
                cesarean_count, blood_type, status, assigned_to,
                assigned_at, disposition, disposition_at, disposition_by,
                has_uz_phone)
               VALUES ($1, $2, $3, $4, $5, $6, $7, $8,
                       'hot', $9, now(), 'manually_added', now(), $9, $10)
               RETURNING id""",
            name,
            city,
            age,
            height,
            weight,
            children_count,
            cesarean_count,
            blood_type,
            telegram_id,
            has_uz_phone,
        )
        logger.info(
            "contact_created_on_conn", contact_id=contact_id, telegram_id=telegram_id
        )
        return contact_id

    # --- adopt (obzvon-add-dedup) --------------------------------------
    # Appended at the END on purpose: `create_contact_on_conn` above carries a
    # PLR0913 suppression that main's copy does not have, and keeping these
    # methods away from it keeps that line out of every port hunk's context.

    async def get_for_update_on_conn(
        self, conn: asyncpg.Connection, contact_id: int
    ) -> Contact | None:
        """Lock ONE live card for the rest of the transaction, or None if gone."""
        row = await conn.fetchrow(
            "SELECT * FROM call_bot.contacts WHERE id = $1 FOR UPDATE",
            contact_id,
        )
        if row is None:
            return None
        return Contact.model_validate(dict(row))

    async def update_fields_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
        fields: dict[str, object],
    ) -> None:
        """Write the merged form fields inside the caller's transaction.

        Column names are checked against the same `_ALLOWED_COLUMNS` whitelist
        the pool-level `update_fields` uses, and a forbidden one RAISES rather
        than being dropped — a silently ignored field would hide a bug.
        """
        bad = fields.keys() - self._ALLOWED_COLUMNS
        if bad:
            logger.error("forbidden_columns_rejected", bad=bad)
            msg = f"Forbidden columns: {bad}"
            raise ValueError(msg)
        if not fields:
            return
        cols = list(fields)
        assignments = ", ".join(f"{c} = ${i + 2}" for i, c in enumerate(cols))
        await conn.execute(
            f"UPDATE call_bot.contacts SET {assignments} WHERE id = $1",
            contact_id,
            *(fields[c] for c in cols),
        )
        logger.info("contact_fields_updated_on_conn", contact_id=contact_id)

    async def mark_adopted_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
        telegram_id: int,
    ) -> None:
        """Hand an existing card to its new owner, exactly like a fresh create.

        The fixed set: `hot` + `manually_added` + the adopter as owner, with the
        call-side leftovers of her previous life cleared (`noanswer_streak`,
        `last_call_status`, `available_from`) so she does not carry a stale
        return-to-queue schedule into the pipeline. `pipeline_added_at` stays
        untouched here — the marker has ONE owner, PipelineEntryService.
        """
        await conn.execute(
            """UPDATE call_bot.contacts
               SET status = 'hot',
                   assigned_to = $2,
                   assigned_at = now(),
                   disposition = 'manually_added',
                   disposition_at = now(),
                   disposition_by = $2,
                   noanswer_streak = 0,
                   last_call_status = NULL,
                   available_from = NULL
               WHERE id = $1""",
            contact_id,
            telegram_id,
        )
        logger.info(
            "contact_adopted_on_conn", contact_id=contact_id, telegram_id=telegram_id
        )

    async def lock_contact_on_conn(
        self, conn: asyncpg.Connection, contact_id: int
    ) -> None:
        """Row-lock ONE contact for the rest of the transaction.

        The finalization guard replaced a unique index, and a check in Python
        is only as good as the lock around it — this closes the check-then-act
        window the index used to close (design G4).
        """
        await conn.execute(
            "SELECT 1 FROM call_bot.contacts WHERE id = $1 FOR UPDATE", contact_id
        )
