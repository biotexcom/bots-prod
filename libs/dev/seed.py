"""Dev seed data — upsert manager + test contacts on debug startup."""

from __future__ import annotations

import asyncpg
import structlog

logger = structlog.get_logger(__name__)

_MANAGER = {
    "telegram_id": 7172139170,
    "pseudonym": "Ruslan",
    "role": "trainee",
    "email": "scrubbed@biotexcom.com",
    "sip_line": "10884",
    "is_active": True,
}

_CONTACTS = [
    {
        "name": "Test Fake 1", "city": "Toshkent",
        "age": 25, "height": 165, "weight": 55,
        "children_count": 0,
    },
    {
        "name": "Test Fake 2", "city": "Samarqand",
        "age": 30, "height": 170, "weight": 60,
        "children_count": 1,
    },
    {
        "name": "Test Fake 3", "city": "Buxoro",
        "age": 28, "height": 168, "weight": 58,
        "children_count": 0,
    },
]


async def run_seed(pool: asyncpg.Pool) -> None:
    """Upsert dev manager + test contacts. Idempotent."""
    await pool.execute(
        """INSERT INTO call_bot.managers
           (telegram_id, pseudonym, role,
            email, sip_line, is_active)
           VALUES ($1, $2, $3, $4, $5, $6)
           ON CONFLICT (telegram_id) DO UPDATE SET
               pseudonym = EXCLUDED.pseudonym,
               role = EXCLUDED.role,
               email = EXCLUDED.email,
               sip_line = EXCLUDED.sip_line,
               is_active = EXCLUDED.is_active""",
        _MANAGER["telegram_id"],
        _MANAGER["pseudonym"],
        _MANAGER["role"],
        _MANAGER["email"],
        _MANAGER["sip_line"],
        _MANAGER["is_active"],
    )
    for c in _CONTACTS:
        await pool.execute(
            """INSERT INTO call_bot.contacts
               (name, city, age, height, weight,
                children_count)
               VALUES ($1, $2, $3, $4, $5, $6)""",
            c["name"],
            c["city"],
            c["age"],
            c["height"],
            c["weight"],
            c["children_count"],
        )
    logger.info("dev_seed_loaded")
