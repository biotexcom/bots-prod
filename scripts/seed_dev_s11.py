#!/usr/bin/env python
# ruff: noqa: T201
"""Wipe dev DB and seed it with a comprehensive Phase S11 list-view fixture.

After running, the trainee Trainee (telegram_id=7172139170) sees ~30 contacts
covering every PriorityGroup, edge cases for name shortening, multi-track
rendering, pagination across 3 pages, and bilingual UZ paths.

Run from the project root:
    .venv/bin/python scripts/seed_dev_s11.py
"""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, date, datetime, timedelta

import asyncpg

DSN = "postgresql:///bots_dev"
TRAINEE_TELEGRAM_ID = 7172139170
TODAY = date(2026, 4, 29)


def _at(d: date, hour: int = 12) -> datetime:
    """Build a TZ-aware datetime at noon for events.created_at ordering."""
    return datetime.combine(d, datetime.min.time().replace(hour=hour), tzinfo=UTC)


async def _wipe(conn: asyncpg.Connection) -> None:
    """Wipe all data except managers (which gets renamed)."""
    await conn.execute("DELETE FROM call_bot.candidate_events;")
    await conn.execute("DELETE FROM call_bot.contact_phones_trash;")
    await conn.execute("DELETE FROM call_bot.contacts_trash;")
    await conn.execute("DELETE FROM call_bot.contact_phones;")
    await conn.execute("DELETE FROM call_bot.contacts;")
    await conn.execute("ALTER TABLE call_bot.contacts ALTER COLUMN id RESTART WITH 1;")
    await conn.execute(
        "ALTER TABLE call_bot.candidate_events ALTER COLUMN id RESTART WITH 1;"
    )


async def _rename_manager(conn: asyncpg.Connection) -> None:
    """Rename Ruslan → Trainee, ensure trainee role + active."""
    await conn.execute(
        """
        UPDATE call_bot.managers
        SET pseudonym = 'Trainee',
            role = 'trainee',
            is_active = true
        WHERE telegram_id = $1
        """,
        TRAINEE_TELEGRAM_ID,
    )


async def _add_contact(
    conn: asyncpg.Connection,
    *,
    name: str | None,
    pipeline_offset_days: int,
    status: str = "hot",
    age: int | None = None,
    city: str | None = None,
) -> int:
    """Insert a contact + ADDED_TO_PIPELINE event. Returns contact_id."""
    pipeline_at = _at(TODAY + timedelta(days=pipeline_offset_days))
    cid = await conn.fetchval(
        """
        INSERT INTO call_bot.contacts (
            name, status, assigned_to, pipeline_added_at, age, city
        )
        VALUES ($1, $2, $3, $4, $5, $6)
        RETURNING id
        """,
        name,
        status,
        TRAINEE_TELEGRAM_ID,
        pipeline_at,
        age,
        city,
    )
    await conn.execute(
        """
        INSERT INTO call_bot.candidate_events (
            contact_id, event_type, payload, created_at, created_by
        )
        VALUES ($1, 'added_to_pipeline', '{}'::jsonb, $2, $3)
        """,
        cid,
        pipeline_at + timedelta(seconds=1),
        TRAINEE_TELEGRAM_ID,
    )
    return cid


async def _emit(
    conn: asyncpg.Connection,
    *,
    contact_id: int,
    event_type: str,
    payload: dict,
    when_offset_days: int,
    hour: int = 13,
) -> int:
    """Append a candidate event with explicit created_at."""
    eid = await conn.fetchval(
        """
        INSERT INTO call_bot.candidate_events (
            contact_id, event_type, payload, created_at, created_by
        )
        VALUES ($1, $2, $3::jsonb, $4, $5)
        RETURNING id
        """,
        contact_id,
        event_type,
        json.dumps(payload),
        _at(TODAY + timedelta(days=when_offset_days), hour=hour),
        TRAINEE_TELEGRAM_ID,
    )
    return eid


async def main() -> None:
    conn = await asyncpg.connect(DSN)
    try:
        async with conn.transaction():
            await _wipe(conn)
            await _rename_manager(conn)

            # ============ NEW (no events) — group 0, 3 contacts ============
            await _add_contact(
                conn, name="Дилнора", pipeline_offset_days=-1, age=24, city="Ташкент"
            )
            await _add_contact(
                conn,
                name="Гульнара Каримова",
                pipeline_offset_days=-2,
                age=27,
                city="Самаркандская",
            )
            await _add_contact(
                conn,
                name="Камила Исраилова Болатовна",
                pipeline_offset_days=-3,
                age=31,
                city="Бухарская",
            )
            # Edge cases:
            await _add_contact(conn, name=None, pipeline_offset_days=-4)
            await _add_contact(conn, name="O'tkir", pipeline_offset_days=-5, age=22)
            await _add_contact(
                conn, name="Дилнора-Гульнара", pipeline_offset_days=-6, age=29
            )

            # ============ WAITING_PERIOD — group 1, 5 contacts =============
            # In time (today+3)
            cid = await _add_contact(
                conn, name="Анора М.", pipeline_offset_days=-7, age=26
            )
            await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "period_waiting",
                    "expected_date": (TODAY + timedelta(days=3)).isoformat(),
                },
                when_offset_days=-7,
            )
            # Tomorrow
            cid = await _add_contact(
                conn, name="Зарина Усманова", pipeline_offset_days=-8
            )
            await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "period_waiting",
                    "expected_date": (TODAY + timedelta(days=1)).isoformat(),
                },
                when_offset_days=-8,
            )
            # Expected today
            cid = await _add_contact(conn, name="Шахноза", pipeline_offset_days=-9)
            await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "period_waiting",
                    "expected_date": TODAY.isoformat(),
                },
                when_offset_days=-9,
            )
            # Overdue 7 days
            cid = await _add_contact(
                conn, name="Мадина Ходжаева", pipeline_offset_days=-10
            )
            await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "period_waiting",
                    "expected_date": (TODAY - timedelta(days=7)).isoformat(),
                },
                when_offset_days=-10,
            )
            # Overdue 30 days (extreme)
            cid = await _add_contact(
                conn, name="Лола Турсунова Икромовна", pipeline_offset_days=-40
            )
            await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "period_waiting",
                    "expected_date": (TODAY - timedelta(days=30)).isoformat(),
                },
                when_offset_days=-40,
            )

            # ============ COKE_ACTIVE — group 4, 3 contacts ================
            # Day 7
            cid = await _add_contact(conn, name="Севара", pipeline_offset_days=-15)
            await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "period_waiting",
                    "expected_date": (TODAY - timedelta(days=10)).isoformat(),
                },
                when_offset_days=-15,
                hour=10,
            )
            await _emit(
                conn,
                contact_id=cid,
                event_type="action_completed",
                payload={"reason_code": "period_started"},
                when_offset_days=-7,
                hour=10,
            )
            await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "coke_course",
                    "start_date": (TODAY - timedelta(days=6)).isoformat(),
                },
                when_offset_days=-7,
                hour=11,
            )
            # Day 21 — today flag
            cid = await _add_contact(
                conn, name="Феруза Алимова", pipeline_offset_days=-30
            )
            await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "coke_course",
                    "start_date": (TODAY - timedelta(days=20)).isoformat(),
                },
                when_offset_days=-21,
            )
            # Day 24 — overdue
            cid = await _add_contact(conn, name="Нилуфар", pipeline_offset_days=-30)
            await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "coke_course",
                    "start_date": (TODAY - timedelta(days=23)).isoformat(),
                },
                when_offset_days=-24,
            )

            # ============ ANALYSES — group 2, 5 contacts ===================
            # Appointed +5 days
            cid = await _add_contact(
                conn, name="Дильноза Каримова", pipeline_offset_days=-5
            )
            await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "analysis",
                    "appointment_date": (TODAY + timedelta(days=5)).isoformat(),
                    "is_retake": False,
                },
                when_offset_days=-5,
            )
            # Appointed today
            cid = await _add_contact(conn, name="Сабина", pipeline_offset_days=-6)
            await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "analysis",
                    "appointment_date": TODAY.isoformat(),
                    "is_retake": False,
                },
                when_offset_days=-6,
            )
            # Not shown — overdue 7 days
            cid = await _add_contact(
                conn, name="Малика Юсупова", pipeline_offset_days=-15
            )
            await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "analysis",
                    "appointment_date": (TODAY - timedelta(days=7)).isoformat(),
                    "is_retake": False,
                },
                when_offset_days=-15,
            )
            # Submitted yesterday — waiting result
            cid = await _add_contact(conn, name="Гузаль", pipeline_offset_days=-10)
            apt_id = await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "analysis",
                    "appointment_date": (TODAY - timedelta(days=1)).isoformat(),
                    "is_retake": False,
                },
                when_offset_days=-10,
            )
            await _emit(
                conn,
                contact_id=cid,
                event_type="analysis_submitted",
                payload={
                    "previous_event_id": apt_id,
                    "submitted_at": (TODAY - timedelta(days=1)).isoformat(),
                },
                when_offset_days=-1,
            )
            # Submitted 7 days ago — overdue result
            cid = await _add_contact(
                conn, name="Шахзода Мирзоева", pipeline_offset_days=-15
            )
            apt_id = await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "analysis",
                    "appointment_date": (TODAY - timedelta(days=8)).isoformat(),
                    "is_retake": False,
                },
                when_offset_days=-15,
            )
            await _emit(
                conn,
                contact_id=cid,
                event_type="analysis_submitted",
                payload={
                    "previous_event_id": apt_id,
                    "submitted_at": (TODAY - timedelta(days=7)).isoformat(),
                },
                when_offset_days=-7,
            )

            # ============ TREATMENT — group 3, 3 contacts ==================
            # Ends in 5 days
            cid = await _add_contact(conn, name="Зебо", pipeline_offset_days=-25)
            apt_id = await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "analysis",
                    "appointment_date": (TODAY - timedelta(days=20)).isoformat(),
                    "is_retake": False,
                },
                when_offset_days=-25,
            )
            await _emit(
                conn,
                contact_id=cid,
                event_type="analysis_submitted",
                payload={
                    "previous_event_id": apt_id,
                    "submitted_at": (TODAY - timedelta(days=20)).isoformat(),
                },
                when_offset_days=-20,
            )
            await _emit(
                conn,
                contact_id=cid,
                event_type="analysis_result",
                payload={
                    "previous_event_id": apt_id,
                    "verdict": "treatment_needed",
                },
                when_offset_days=-19,
            )
            await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "treatment",
                    "end_date": (TODAY + timedelta(days=5)).isoformat(),
                    "description_ru": "пьёт антибиотики",
                    "description_uz": "antibiotik ichmoqda",
                },
                when_offset_days=-19,
                hour=14,
            )
            # Ends today
            cid = await _add_contact(
                conn, name="Озода Шарипова", pipeline_offset_days=-30
            )
            apt_id = await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "analysis",
                    "appointment_date": (TODAY - timedelta(days=25)).isoformat(),
                    "is_retake": False,
                },
                when_offset_days=-30,
            )
            await _emit(
                conn,
                contact_id=cid,
                event_type="analysis_result",
                payload={"previous_event_id": apt_id, "verdict": "treatment_needed"},
                when_offset_days=-22,
            )
            await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "treatment",
                    "end_date": TODAY.isoformat(),
                    "description_ru": "лечится",
                    "description_uz": "davolanmoqda",
                },
                when_offset_days=-22,
                hour=14,
            )
            # Ended 3 days ago — overdue
            cid = await _add_contact(conn, name="Камила", pipeline_offset_days=-30)
            apt_id = await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "analysis",
                    "appointment_date": (TODAY - timedelta(days=28)).isoformat(),
                    "is_retake": False,
                },
                when_offset_days=-30,
            )
            await _emit(
                conn,
                contact_id=cid,
                event_type="analysis_result",
                payload={"previous_event_id": apt_id, "verdict": "treatment_needed"},
                when_offset_days=-25,
            )
            await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "treatment",
                    "end_date": (TODAY - timedelta(days=3)).isoformat(),
                    "description_ru": "капельницы",
                    "description_uz": "tomchi davolanish",
                },
                when_offset_days=-25,
                hour=14,
            )

            # ============ OTHER (Track C) — group 5, 3 contacts ============
            # Short description, ends +10
            cid = await _add_contact(conn, name="Айгуль", pipeline_offset_days=-10)
            await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "other",
                    "end_date": (TODAY + timedelta(days=10)).isoformat(),
                    "description_ru": "массаж",
                    "description_uz": "massaj",
                },
                when_offset_days=-10,
            )
            # Long-ish description (truncated by LLM in real usage; here pre-clamped)
            cid = await _add_contact(
                conn, name="Лазиза Ибрагимова", pipeline_offset_days=-12
            )
            await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "other",
                    "end_date": (TODAY + timedelta(days=30)).isoformat(),
                    "description_ru": "в больнице",
                    "description_uz": "kasalxonada",
                },
                when_offset_days=-12,
            )
            # Overdue 5 days
            cid = await _add_contact(conn, name="Маржона", pipeline_offset_days=-15)
            await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "other",
                    "end_date": (TODAY - timedelta(days=5)).isoformat(),
                    "description_ru": "гости",
                    "description_uz": "mehmonlar",
                },
                when_offset_days=-15,
            )

            # ============ IDLE — group 6, 2 contacts =======================
            # All Track A closed_success 30 days ago
            cid = await _add_contact(conn, name="Нозима", pipeline_offset_days=-60)
            await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "coke_course",
                    "start_date": (TODAY - timedelta(days=51)).isoformat(),
                },
                when_offset_days=-51,
            )
            await _emit(
                conn,
                contact_id=cid,
                event_type="action_completed",
                payload={"reason_code": "coke_course_finished"},
                when_offset_days=-30,
            )
            # Track B no_show 14 days ago — closed_negative
            cid = await _add_contact(
                conn, name="Заррина Маматова", pipeline_offset_days=-30
            )
            apt_id = await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "analysis",
                    "appointment_date": (TODAY - timedelta(days=20)).isoformat(),
                    "is_retake": False,
                },
                when_offset_days=-30,
            )
            await _emit(
                conn,
                contact_id=cid,
                event_type="action_cancelled",
                payload={
                    "previous_event_id": apt_id,
                    "reason_code": "no_show",
                    "reason_ru": "не дозвонились",
                    "reason_uz": "qo'ng'iroq qabul qilmadi",
                },
                when_offset_days=-14,
            )

            # ============ REJECTED — group 7, 2 contacts ===================
            cid = await _add_contact(conn, name="Дилфуза", pipeline_offset_days=-20)
            apt_id = await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "analysis",
                    "appointment_date": (TODAY - timedelta(days=10)).isoformat(),
                    "is_retake": False,
                },
                when_offset_days=-20,
            )
            await _emit(
                conn,
                contact_id=cid,
                event_type="analysis_result",
                payload={
                    "previous_event_id": apt_id,
                    "verdict": "rejected",
                    "doctor_note_ru": "не подходит",
                    "doctor_note_uz": "mos kelmaydi",
                },
                when_offset_days=-1,
            )
            await _emit(
                conn,
                contact_id=cid,
                event_type="contact_rejected",
                payload={"reason_code": "doctor_reject"},
                when_offset_days=-1,
                hour=15,
            )
            cid = await _add_contact(
                conn, name="Адиба Нурматова", pipeline_offset_days=-60
            )
            await _emit(
                conn,
                contact_id=cid,
                event_type="contact_rejected",
                payload={
                    "reason_code": "doctor_reject",
                    "reason_ru": "анемия",
                    "reason_uz": "kamqonlik",
                },
                when_offset_days=-30,
            )

            # ============ NOT_JOINED — group 8, 2 contacts =================
            cid = await _add_contact(conn, name="Гулноза", pipeline_offset_days=-30)
            await _emit(
                conn,
                contact_id=cid,
                event_type="contact_not_joined_program",
                payload={"reason_ru": "передумала", "reason_uz": "fikrini o'zgartirdi"},
                when_offset_days=-2,
            )
            cid = await _add_contact(
                conn, name="Камила Бахтиёровна", pipeline_offset_days=-90
            )
            await _emit(
                conn,
                contact_id=cid,
                event_type="contact_not_joined_program",
                payload={"reason_ru": "передумала", "reason_uz": "fikrini o'zgartirdi"},
                when_offset_days=-14,
            )

            # ============ Multi-track — both Period + Analyses =============
            cid = await _add_contact(conn, name="Зебинисо", pipeline_offset_days=-15)
            await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "period_waiting",
                    "expected_date": (TODAY - timedelta(days=5)).isoformat(),
                },
                when_offset_days=-15,
                hour=10,
            )
            await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "analysis",
                    "appointment_date": TODAY.isoformat(),
                    "is_retake": False,
                },
                when_offset_days=-10,
                hour=11,
            )

            # ============ Multi-track — Treatment + Period waiting =========
            cid = await _add_contact(
                conn,
                name="Шохиста Каримова Бахтиёровна",
                pipeline_offset_days=-30,
            )
            apt_id = await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "analysis",
                    "appointment_date": (TODAY - timedelta(days=25)).isoformat(),
                    "is_retake": False,
                },
                when_offset_days=-30,
            )
            await _emit(
                conn,
                contact_id=cid,
                event_type="analysis_result",
                payload={
                    "previous_event_id": apt_id,
                    "verdict": "treatment_needed",
                },
                when_offset_days=-22,
            )
            await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "treatment",
                    "end_date": (TODAY + timedelta(days=3)).isoformat(),
                    "description_ru": "лечится",
                    "description_uz": "davolanmoqda",
                },
                when_offset_days=-22,
                hour=14,
            )
            await _emit(
                conn,
                contact_id=cid,
                event_type="action_scheduled",
                payload={
                    "kind": "period_waiting",
                    "expected_date": (TODAY + timedelta(days=10)).isoformat(),
                },
                when_offset_days=-10,
                hour=10,
            )

        # End transaction. Now report counts.
        rows = await conn.fetch(
            """
            SELECT
                (SELECT count(*) FROM call_bot.managers) AS managers,
                (SELECT count(*) FROM call_bot.contacts) AS contacts,
                (SELECT count(*) FROM call_bot.candidate_events) AS events
            """,
        )
        print(f"[seed] {dict(rows[0])}")
        managers = await conn.fetch(
            "SELECT id, telegram_id, pseudonym, role, is_active FROM call_bot.managers"
        )
        for m in managers:
            print(f"[manager] {dict(m)}")
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
