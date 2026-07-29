"""The startup sweep for confirms that never finished (fix-2 §4.11).

The instant-✅ path redraws the manager's card BEFORE the heavy work, and opens
one `unfinished_confirms` row for the window in between. Normally the row is
deleted the moment the work lands. A row that OUTLIVES that window means the
process died mid-confirm — the card is showing a state the database never got,
and nobody is left to say so.

This runs once at boot, beside the migrations, and pages every leftover. There
is deliberately NO replay (owner: «я исправлю сразу сам») — the point is that a
human is told, not that the machine guesses.
"""

from __future__ import annotations

import asyncpg
import structlog

from apps.potential.repositories.unfinished_confirms_repo import (
    UnfinishedConfirmsRepo,
)

logger = structlog.get_logger(__name__)

# Older than this and the confirm cannot still be running: the brain turn is
# seconds, not minutes (design §4.11 names 120 s).
STALE_AFTER_SECONDS = 120


async def page_stale_confirms(pool: asyncpg.Pool) -> int:
    """Page every confirm left in flight by a dead process. Returns the count.

    Boot must never be blocked by this: a DB hiccup here is logged and the bot
    starts anyway — the sweep is a safety net, not a precondition.
    """
    logger.info("unfinished_confirm_sweep_started")
    try:
        rows = await UnfinishedConfirmsRepo(pool).stale(STALE_AFTER_SECONDS)
    except (asyncpg.PostgresError, asyncpg.InterfaceError):
        logger.exception("unfinished_confirm_sweep_failed")
        return 0
    for row in rows:
        # ERROR → the Telegram error topic (logging.md §5): a manager pressed ✅,
        # saw her card redraw, and the work never landed.
        logger.error(
            "unfinished_confirm_stale",
            row_id=row.id,
            contact_id=row.contact_id,
            manager_id=row.manager_id,
            confirm_msg_id=row.confirm_msg_id,
            created_at=row.created_at.isoformat(),
            facts=row.facts,
        )
    logger.info("unfinished_confirm_sweep_completed", stale=len(rows))
    return len(rows)
