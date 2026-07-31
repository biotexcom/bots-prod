"""Per-number transaction-scoped advisory locks — the save-side phone guard.

GLOBAL LOCK ORDER (pin — a deadlock is the only way to get this wrong): a site
that combines locks takes the ad-assignment lock FIRST
(`AD_ASSIGN_ADVISORY_LOCK_KEY`), then the digit locks in SORTED order. Sorted
acquisition inside one site is what makes two concurrent savers with
OVERLAPPING numbers deadlock-free. `hashtext` collisions cost only a false
serialization of two unrelated numbers — harmless at this volume.

The lock is `xact`-scoped, so it releases with the transaction and there is
nothing to unlock by hand. Never hold it across an external call: the save
transaction it guards makes none (postgres-patterns §6).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from libs.core.constants import PHONE_GUARD_LOCK_NS

if TYPE_CHECKING:
    from collections.abc import Sequence

    import asyncpg


async def lock_phone_digits(conn: asyncpg.Connection, digits: Sequence[str]) -> None:
    """Take `pg_advisory_xact_lock(NS, hashtext(d))` for each digit key, sorted."""
    for key in sorted(set(digits)):
        await conn.execute(
            "SELECT pg_advisory_xact_lock($1, hashtext($2))",
            PHONE_GUARD_LOCK_NS,
            key,
        )
