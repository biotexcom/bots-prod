"""Dev seed data — upsert manager + test contacts on debug startup."""

from __future__ import annotations

import structlog

from supabase import AsyncClient

logger = structlog.get_logger(__name__)

_MANAGER = {
    "telegram_id": 7172139170,
    "name": "Ruslan",
    "role": "trainee",
    "email": "scrubbed@biotexcom.com",
    "sip_line": "10884",
    "is_active": True,
}

_CONTACTS = [
    {
        "phone": "+998900000001",
        "name": "Test Fake 1",
        "city": "Toshkent",
        "age": 25,
        "height": 165,
        "weight": 55,
        "children_count": 0,
        "status": "new",
    },
    {
        "phone": "+998900000002",
        "name": "Test Fake 2",
        "city": "Samarqand",
        "age": 30,
        "height": 170,
        "weight": 60,
        "children_count": 1,
        "status": "new",
    },
    {
        "phone": "+998900000003",
        "name": "Test Fake 3",
        "city": "Buxoro",
        "age": 28,
        "height": 168,
        "weight": 58,
        "children_count": 0,
        "status": "new",
    },
    {
        "phone": "+998111111111",
        "name": "Test Dead Number",
        "city": "Navoiy",
        "age": 22,
        "height": 160,
        "weight": 50,
        "children_count": 0,
        "status": "new",
    },
    {
        "phone": "+998222222222",
        "name": "Test Wrong Format",
        "city": "Andijon",
        "age": 35,
        "height": 175,
        "weight": 65,
        "children_count": 2,
        "status": "new",
    },
]


async def run_seed(supabase: AsyncClient) -> None:
    """Upsert dev manager + test contacts. Idempotent."""
    await (
        supabase.table("managers")
        .upsert(
            _MANAGER,
            on_conflict="telegram_id",
        )
        .execute()
    )
    await (
        supabase.schema("call_bot")
        .table("contacts")
        .upsert(
            _CONTACTS,
            on_conflict="phone",
        )
        .execute()
    )
    logger.info("dev_seed_loaded")
