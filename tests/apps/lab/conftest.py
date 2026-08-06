"""Lab test fixtures — real local Postgres via asyncpg.

The lab tables (`lab_sends`/`lab_events`) live in the `lab` migration namespace,
which every per-worker DB already carries (cloned from the pre-migrated template
— see `tests/conftest.py::worker_db_url`). `db_pool` aliases the session pool;
`cleanup_lab` truncates the lab tables FK-first between tests.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime
from typing import Any

import asyncpg
import pytest
import pytest_asyncio

from apps.lab.models.send import LabSend
from libs.rooms.models import RoomLanguage, RoomRef

# Factory defaults (defaults-dict style keeps the factory under the 8-arg cap;
# the unknown-field check preserves the typo protection named kwargs gave).
_SEND_DEFAULTS: dict[str, Any] = {
    "send_id": 1,
    "lab_id": 7,
    "program": "surrogate",
    "passport_file_id": "passport-file",
    "status": "announced",
    "board_message_id": 100,
    "topic_thread_id": None,
    "snapshot": None,
    "contact_id": None,
    "appointment_date": None,
}


@pytest.fixture
def make_lab_send() -> Callable[..., LabSend]:
    """Factory for a LabSend with sensible defaults (no DB)."""

    def _make(**overrides: Any) -> LabSend:
        unknown = set(overrides) - set(_SEND_DEFAULTS)
        if unknown:
            raise TypeError(f"unknown LabSend factory fields: {sorted(unknown)}")
        vals = {**_SEND_DEFAULTS, **overrides}
        created = datetime(2026, 6, 12, 9, 0, tzinfo=UTC)
        return LabSend.model_validate(
            {
                "id": vals["send_id"],
                "lab_id": vals["lab_id"],
                "program": vals["program"],
                "passport_file_id": vals["passport_file_id"],
                "status": vals["status"],
                "board_message_id": vals["board_message_id"],
                "topic_thread_id": vals["topic_thread_id"],
                "snapshot": vals["snapshot"] or {},
                "contact_id": vals["contact_id"],
                "appointment_date": vals["appointment_date"],
                "created_at": created,
                "last_activity_at": created,
            }
        )

    return _make


@pytest_asyncio.fixture(loop_scope="session")
async def db_pool(test_pool: asyncpg.Pool) -> asyncpg.Pool:
    """Alias of the session asyncpg pool, for lab repo/migration tests."""
    return test_pool


# --- T24: a lab is a PAIR of rooms -------------------------------------------


def one_room(
    group_id: int, *, language: RoomLanguage = "uz", room_id: int = 1
) -> dict[RoomLanguage, RoomRef]:
    """A single-room `LabConfig.rooms` mapping — the pre-two-rooms shape.

    Most lab tests predate the room pair and only care that the lab has ONE chat.
    They say so through this helper rather than each inventing a mapping, so the
    day a test needs a real PAIR it is visible at its own call site.
    """
    return {language: RoomRef(room_id=room_id, group_id=group_id, language=language)}


def two_rooms(uz_group: int, ru_group: int) -> dict[RoomLanguage, RoomRef]:
    """A real pair — what a lab looks like after the two-rooms concept."""
    return {
        "uz": RoomRef(room_id=1, group_id=uz_group, language="uz"),
        "ru": RoomRef(room_id=2, group_id=ru_group, language="ru"),
    }


async def _delete_lab_data(pool: asyncpg.Pool) -> None:
    """Delete lab test data in FK-safe order (events reference sends)."""
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM call_bot.lab_intake_queue")
        await conn.execute("DELETE FROM call_bot.lab_events")
        await conn.execute("DELETE FROM call_bot.lab_sends")


@pytest_asyncio.fixture(loop_scope="session")
async def cleanup_lab(db_pool: asyncpg.Pool) -> AsyncIterator[None]:
    """Clean lab tables before and after each test."""
    await _delete_lab_data(db_pool)
    yield
    await _delete_lab_data(db_pool)


# --- queue №10: reading the RICH card in a test ------------------------------
# The card stopped being a photo with an HTML caption and became a block tree,
# so an assertion that used to read `kwargs["caption"]` reads the tree instead.
# These three helpers are the ONE place that knows its shape — the assertions
# themselves keep checking exactly what they checked before.


def _rich_payload(rich: object) -> dict[str, Any] | list[Any]:
    """A rich message (or a slice of one) as plain JSON-ish data."""
    if isinstance(rich, dict | list):
        return rich
    dumped: dict[str, Any] = rich.model_dump(exclude_none=True)  # type: ignore[attr-defined]
    return dumped


def rich_text(rich: object) -> str:
    """Every human-readable string in a rich card, newline-joined.

    Paragraph text, bold nodes and a group's `summary` all count: they are what
    a person sees. Use it wherever a test used to read the caption.

    A paragraph's `text` may be a bare string OR a list mixing bare strings with
    formatting nodes (`«bar »` + a bold counter is exactly that), so BOTH shapes
    are collected — a walker that only descended into dicts would silently drop
    the unformatted half of a mixed line."""
    out: list[str] = []

    def walk(node: object, *, displayed: bool) -> None:
        """`displayed` marks the subtree hanging off a `summary`/`text` key —
        only there is a bare string a WORD. Without the flag the walk would
        harvest `"type": "paragraph"` and the photo's file id too."""
        if isinstance(node, str):
            if displayed:
                out.append(node)
        elif isinstance(node, list):
            for item in node:
                walk(item, displayed=displayed)
        elif isinstance(node, dict):
            for key, value in node.items():
                walk(value, displayed=key in ("summary", "text"))

    walk(_rich_payload(rich), displayed=False)
    return "\n".join(out)


def rich_rows(rich: object) -> list[tuple[str, bool]]:
    """The checklist rows as (name, checked) — the typed ✅/⬜ glyphs are gone,
    so a test that asserted on them asserts on this."""
    rows: list[tuple[str, bool]] = []

    def walk(node: object) -> None:
        if isinstance(node, dict):
            if node.get("has_checkbox"):
                name = rich_text(node.get("blocks") or [])
                rows.append((name, bool(node.get("is_checked"))))
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(_rich_payload(rich))
    return rows


def rich_zone_text(rich: object) -> str:
    """The card's OWN zones only — header, bar+counter, state line, manager.

    The checklist rows are excluded on purpose: they are panel-item names the
    lab owns (several carry parentheses), so a style rule about how the CARD
    writes its own lines must not be read against them."""
    payload = _rich_payload(rich)
    assert isinstance(payload, dict)
    zones = [
        b
        for b in (payload.get("blocks") or [])
        if isinstance(b, dict) and b.get("type") != "details"
    ]
    return rich_text(zones)


def rich_groups(rich: object) -> list[str]:
    """The collapsed group titles, in render order."""
    payload = _rich_payload(rich)
    assert isinstance(payload, dict)
    return [
        str(b.get("summary"))
        for b in (payload.get("blocks") or [])
        if isinstance(b, dict) and b.get("type") == "details"
    ]
