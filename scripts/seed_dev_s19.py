#!/usr/bin/env python
# ruff: noqa: T201
"""Seed dev DB for verifying ALL S19 list features (S19a + S19b).

Features covered:
  S19a: bold header, progress counter, bold names, abbreviated months,
        NEW-first priority, pagination popups, refresh popup.
  S19b: relative days (future/today/overdue), coke N/21, «short» text,
        filter pagination, idle date-only.

Run:  .venv/bin/python scripts/seed_dev_s19.py
"""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, date, datetime, timedelta

import asyncpg

DSN = "postgresql:///bots_dev"
TID = 7172139170
TODAY = date.today()


def _at(d: date, h: int = 12) -> datetime:
    return datetime.combine(d, datetime.min.time().replace(hour=h), tzinfo=UTC)


async def _wipe(c: asyncpg.Connection) -> None:
    for t in [
        "candidate_events", "contact_phones_trash", "contacts_trash",
        "contact_phones", "contacts",
    ]:
        await c.execute(f"DELETE FROM call_bot.{t};")
    await c.execute("ALTER TABLE call_bot.contacts ALTER COLUMN id RESTART WITH 1;")
    await c.execute("ALTER TABLE call_bot.candidate_events ALTER COLUMN id RESTART WITH 1;")


async def _mgr(c: asyncpg.Connection) -> None:
    await c.execute(
        "UPDATE call_bot.managers SET pseudonym='Trainee', role='trainee', is_active=true WHERE telegram_id=$1",
        TID,
    )


P = tuple[str, bool, str | None, bool]


async def _add(
    c: asyncpg.Connection, *, name: str | None, ago: int,
    status: str = "hot", age: int | None = None, city: str | None = None,
    prog: str | None = None, height: int | None = None, weight: int | None = None,
    kids: int | None = None, cesar: int | None = None, blood: str | None = None,
    phones: list[P] | None = None,
) -> int:
    at = _at(TODAY - timedelta(days=ago))
    cid: int = await c.fetchval(
        """INSERT INTO call_bot.contacts (
            name, status, assigned_to, pipeline_added_at, age, city,
            program_type, height, weight, children_count, cesarean_count, blood_type
        ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12) RETURNING id""",
        name, status, TID, at, age, city, prog, height, weight, kids, cesar, blood,
    )
    await c.execute(
        "INSERT INTO call_bot.candidate_events (contact_id,event_type,payload,created_at,created_by) VALUES ($1,'added_to_pipeline','{}'::jsonb,$2,$3)",
        cid, at + timedelta(seconds=1), TID,
    )
    if phones:
        for i, (ph, tg, tgu, wa) in enumerate(phones):
            await c.execute(
                "INSERT INTO call_bot.contact_phones (contact_id,phone,country_code,is_primary,has_telegram,telegram_username,has_whatsapp) VALUES ($1,$2,'UZ',$3,$4,$5,$6)",
                cid, ph, i == 0, tg, tgu, wa,
            )
    return cid


async def _ev(c: asyncpg.Connection, *, cid: int, tp: str, p: dict, ago: int, h: int = 13) -> int:
    return await c.fetchval(
        "INSERT INTO call_bot.candidate_events (contact_id,event_type,payload,created_at,created_by) VALUES ($1,$2,$3::jsonb,$4,$5) RETURNING id",
        cid, tp, json.dumps(p), _at(TODAY - timedelta(days=ago), h=h), TID,
    )


def _d(offset: int) -> str:
    return (TODAY + timedelta(days=offset)).isoformat()


async def main() -> None:
    conn = await asyncpg.connect(DSN)
    try:
        async with conn.transaction():
            await _wipe(conn)
            await _mgr(conn)

            # ══════════════════════════════════════════════════════
            # Group: NEW (3) — verify NEW-first priority (S19a §7)
            # Expected list lines: just "🆕" inline with bold name
            # ══════════════════════════════════════════════════════

            # 1. Full profile — verifies bold name + HTML escaping
            await _add(conn, name="Фарида Хасанова", ago=1, age=24,
                city="Ташкент", height=168, weight=60, kids=1, blood="II-",
                phones=[("+998901234501", True, "farida_kh", True)])

            # 2. Multiple phones
            await _add(conn, name="Гулчехра Ибрагимова", ago=2, age=26,
                city="Андижанская", height=155, weight=48,
                phones=[
                    ("+998901234502", True, None, True),
                    ("+998931234502", False, None, False),
                ])

            # 3. No name — verifies "без имени" bold fallback
            await _add(conn, name=None, ago=3,
                phones=[("+998901234503", False, None, False)])

            # ══════════════════════════════════════════════════════
            # Group: FINAL (2) — flight_rescheduled
            # Expected: 🎉 {date} через N дн. + «short»
            # ══════════════════════════════════════════════════════

            # 4. Flight in 3 days — relative future + «short» + abbreviated month if June
            cid = await _add(conn, name="Дилором Файзиева", ago=90, age=28,
                city="Ташкент", prog="surrogate", height=165, weight=58,
                kids=2, cesar=1, blood="II+",
                phones=[
                    ("+998901234504", True, "dilorom_f", True),
                    ("+998931234504", False, None, False),
                ])
            await _ev(conn, cid=cid, tp="dif_injected",
                p={"date": _d(-30)}, ago=30)
            await _ev(conn, cid=cid, tp="flight_rescheduled",
                p={"new_date": _d(3),
                   "short_ru": "Ташкент—Москва UZ101", "short_uz": "Toshkent—Moskva UZ101",
                   "full_ru": "Рейс UZ101 06:30, терминал 2", "full_uz": "Reys UZ101 06:30, terminal 2"},
                ago=5)

            # 5. Flight tomorrow — через 1 дн.
            cid = await _add(conn, name="Мафтуна Азимова", ago=120, age=30,
                city="Самаркандская", prog="surrogate", height=170, weight=62,
                kids=3, blood="III+",
                phones=[("+998901234505", True, None, True)])
            await _ev(conn, cid=cid, tp="dif_injected",
                p={"date": _d(-45)}, ago=45)
            await _ev(conn, cid=cid, tp="flight_rescheduled",
                p={"new_date": _d(1),
                   "short_ru": "билеты куплены, завтра", "short_uz": "chiptalar, ertaga",
                   "full_ru": "Билеты куплены, трансфер организован", "full_uz": "Chiptalar sotib olingan, transfer tashkil etilgan"},
                ago=3)

            # ══════════════════════════════════════════════════════
            # Group: DIF (2) — dif_rescheduled
            # Expected: 💉 {date} через N дн. + «short»
            # ══════════════════════════════════════════════════════

            # 6. DIF in 8 days
            cid = await _add(conn, name="Зулфия Рахимова", ago=60, age=27,
                city="Бухарская", prog="surrogate", height=163, weight=55, blood="I+",
                phones=[("+998901234506", True, "zulfiya_r", False)])
            await _ev(conn, cid=cid, tp="dif_rescheduled",
                p={"new_date": _d(8),
                   "short_ru": "клиника Нуроний 10:00", "short_uz": "Nuroniy klinikasi 10:00",
                   "full_ru": "Клиника Нуроний, 10:00, кабинет 3", "full_uz": "Nuroniy klinikasi, 10:00, 3-xona"},
                ago=3)

            # 7. DIF in 25 days + coke day 6 — multi-track D+A
            #    Expected: 💉 {date} через 25 дн. + «short» + 💊 {date} 6/21
            cid = await _add(conn, name="Нигора Каримова", ago=50, age=25,
                city="Навоийская", prog="surrogate", height=160, weight=52,
                kids=1, blood="IV+",
                phones=[("+998901234507", True, None, True)])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "coke_course", "start_date": _d(-5)}, ago=5, h=10)
            await _ev(conn, cid=cid, tp="dif_rescheduled",
                p={"new_date": _d(25),
                   "short_ru": "ждём окончания коков", "short_uz": "kok tugashini kutamiz",
                   "full_ru": "Подождать завершения курса Кок, потом ДИФ", "full_uz": "Kok kursini tugatishni kutish kerak, keyin DIF"},
                ago=2)

            # ══════════════════════════════════════════════════════
            # Group: WAITING_DONOR_VERDICT (1)
            # Expected: 🥼🥼 {past_date} ⚠️ N дн. назад (always overdue)
            # No «short» during waiting — only populated on donor result
            # ══════════════════════════════════════════════════════

            # 8. 1st doctor OK 12 days ago, waiting for 2nd
            cid = await _add(conn, name="Мунира Султанова", ago=40, age=29,
                city="Ташкент", prog="surrogate_donor", height=162, weight=56,
                kids=2, cesar=1, blood="III-",
                phones=[("+998901234508", True, "munira_s", True)])
            apt = await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "analysis", "appointment_date": _d(-20), "is_retake": False}, ago=25)
            await _ev(conn, cid=cid, tp="analysis_submitted",
                p={"previous_event_id": apt, "submitted_at": _d(-20)}, ago=20)
            await _ev(conn, cid=cid, tp="analysis_result",
                p={"previous_event_id": apt, "verdict": "ok"}, ago=12)

            # ══════════════════════════════════════════════════════
            # Group: ANALYSES (4) — no «short» text
            # Expected: 🧪 {date} через N дн. / сегодня / 🥼 {date}
            # ══════════════════════════════════════════════════════

            # 9. Appointment in 5 days — future relative
            cid = await _add(conn, name="Дильноза Каримова", ago=10, age=25,
                city="Сурхандарьинская", height=167, weight=59, blood="I-",
                phones=[("+998901234509", True, None, True)])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "analysis", "appointment_date": _d(5), "is_retake": False}, ago=10)

            # 10. Appointment TODAY — сегодня
            cid = await _add(conn, name="Сабина Юлдашева", ago=8, age=23,
                height=158, weight=50,
                phones=[("+998901234510", False, None, False)])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "analysis", "appointment_date": _d(0), "is_retake": False}, ago=8)

            # 11. Submitted → 🥼 doctor waiting, result in 5 days
            cid = await _add(conn, name="Гузаль Миркамилова", ago=15, age=27,
                blood="II+", height=164, weight=57,
                phones=[("+998901234511", True, "guzal_m", False)])
            apt = await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "analysis", "appointment_date": _d(-3), "is_retake": False}, ago=15)
            await _ev(conn, cid=cid, tp="analysis_submitted",
                p={"previous_event_id": apt, "submitted_at": _d(-2), "result_date": _d(5)}, ago=2)

            # 12. Appointment overdue 4 days — ⚠️ relative
            cid = await _add(conn, name="Шахзода Мирзоева", ago=12, age=28,
                phones=[("+998901234512", True, None, True)])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "analysis", "appointment_date": _d(-4), "is_retake": False}, ago=12)

            # ══════════════════════════════════════════════════════
            # Group: TREATMENT (2) — with «short» text
            # Expected: 🤒 {date} через N дн. + «antibiotics» / ⚠️ + «drips»
            # ══════════════════════════════════════════════════════

            # 13. Treatment ends in 7 days — future + «антибиотики»
            cid = await _add(conn, name="Зебо Рахматуллаева", ago=35, age=26,
                city="Джизакская", height=166, weight=61, kids=2, blood="III+",
                phones=[("+998901234513", True, None, True)])
            apt = await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "analysis", "appointment_date": _d(-25), "is_retake": False}, ago=35)
            await _ev(conn, cid=cid, tp="analysis_submitted",
                p={"previous_event_id": apt, "submitted_at": _d(-25)}, ago=25)
            await _ev(conn, cid=cid, tp="analysis_result",
                p={"previous_event_id": apt, "verdict": "treatment_needed"}, ago=22)
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "treatment", "end_date": _d(7),
                   "short_ru": "курс антибиотиков 3 нед", "short_uz": "3 hafta antibiotik kursi",
                   "full_ru": "курс антибиотиков 3 недели по назначению врача", "full_uz": "vrach tayinlovi bo'yicha 3 hafta antibiotik kursi"},
                ago=22, h=14)

            # 14. Treatment overdue 3 days — ⚠️ + «капельницы»
            cid = await _add(conn, name="Озода Шарипова", ago=40, age=31,
                city="Кашкадарьинская", height=172, weight=68, cesar=2,
                phones=[("+998901234514", True, "ozoda_sh", True)])
            apt = await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "analysis", "appointment_date": _d(-30), "is_retake": False}, ago=40)
            await _ev(conn, cid=cid, tp="analysis_result",
                p={"previous_event_id": apt, "verdict": "treatment_needed"}, ago=28)
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "treatment", "end_date": _d(-3),
                   "short_ru": "капельницы 2 недели", "short_uz": "2 hafta tomchilatish",
                   "full_ru": "капельницы два раза в день, две недели", "full_uz": "kuniga 2 marta, ikki hafta tomchilatish"},
                ago=28, h=14)

            # ══════════════════════════════════════════════════════
            # Group: WAITING_PERIOD (3) — no «short»
            # Expected: 🌙 {date} через N дн. / сегодня / ⚠️ N дн. назад
            # ══════════════════════════════════════════════════════

            # 15. Expected in 5 days — future
            cid = await _add(conn, name="Анора Мирзаева", ago=12, age=26,
                height=160, weight=53, blood="I+",
                phones=[("+998901234515", True, None, False)])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "period_waiting", "expected_date": _d(5)}, ago=12)

            # 16. Expected TODAY — сегодня
            cid = await _add(conn, name="Шахноза Алиева", ago=14, age=24,
                phones=[("+998901234516", False, None, False)])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "period_waiting", "expected_date": _d(0)}, ago=14)

            # 17. Overdue 10 days — ⚠️
            cid = await _add(conn, name="Мадина Ходжаева", ago=20, age=29,
                city="Ферганская", height=156, weight=50,
                phones=[("+998901234517", True, "madina_kh", True)])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "period_waiting", "expected_date": _d(-10)}, ago=20)

            # ══════════════════════════════════════════════════════
            # Group: COKE (3) — N/21 counter, no «short»
            # Expected: 💊 {end_date} 7/21 / 21/21 / 21/21 ⚠️ 4 дн. назад
            # ══════════════════════════════════════════════════════

            # 18. Coke day 7 — 7/21
            cid = await _add(conn, name="Севара Ташпулатова", ago=25, age=27,
                height=163, weight=55, blood="IV-",
                phones=[("+998901234518", True, None, True)])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "period_waiting", "expected_date": _d(-12)}, ago=25, h=10)
            await _ev(conn, cid=cid, tp="action_completed",
                p={"reason_code": "period_started"}, ago=7, h=10)
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "coke_course", "start_date": _d(-6)}, ago=7, h=11)

            # 19. Coke day 21 — 21/21 (last day)
            cid = await _add(conn, name="Феруза Алимова", ago=45, age=30,
                phones=[("+998901234519", True, "feruza_a", False)])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "coke_course", "start_date": _d(-20)}, ago=21)

            # 20. Coke day 25 (overdue 4) — 21/21 ⚠️ 4 дн. назад
            cid = await _add(conn, name="Нилуфар Бабаева", ago=50, age=28,
                phones=[("+998901234520", True, None, True)])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "coke_course", "start_date": _d(-24)}, ago=25)

            # ══════════════════════════════════════════════════════
            # Group: OTHER (3) — with «short»
            # Expected: 🔖 {date} через N дн. + «massage» / ⚠️ + «wedding» / 🔖 + «ГВ»
            # ══════════════════════════════════════════════════════

            # 21. Other in 10 days + «массаж»
            cid = await _add(conn, name="Айгуль Насырова", ago=15, age=25,
                city="Ташкент", height=169, weight=62,
                phones=[("+998901234521", True, "aygul_n", True)])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "other", "end_date": _d(10),
                   "short_ru": "курс массажа от врача", "short_uz": "vrach buyurtmasi massaj",
                   "full_ru": "курс массажа по рекомендации врача, 10 сеансов", "full_uz": "vrach tavsiyasi bo'yicha massaj kursi, 10 seans"},
                ago=15)

            # 22. Other overdue 5 days + «на свадьбе»
            cid = await _add(conn, name="Маржона Тошматова", ago=20, age=32,
                phones=[("+998901234522", False, None, False)])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "other", "end_date": _d(-5),
                   "short_ru": "свадьба сестры в Бухаре", "short_uz": "Buxoroda singlisi to'yi",
                   "full_ru": "уехала на свадьбу сестры в Бухару, вернётся через неделю", "full_uz": "Buxoroga singlisi to'yiga ketgan, bir haftada qaytadi"},
                ago=20)

            # 23. Other no date + «ГВ» — just 🔖 + «short»
            cid = await _add(conn, name="Камола Сафарова", ago=18, age=23,
                phones=[("+998901234523", True, None, False)])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "other",
                   "short_ru": "ГВ ещё 4 месяца", "short_uz": "ko'krak suti yana 4 oy",
                   "full_ru": "грудное вскармливание, ребёнку 8 мес, ждём завершения", "full_uz": "ko'krak suti, bolaga 8 oy, tugatishini kutamiz"},
                ago=18)

            # ══════════════════════════════════════════════════════
            # Group: MULTI-TRACK (2) — verify multiple ↳ lines
            # ══════════════════════════════════════════════════════

            # 24. Treatment in 5d + Period in 8d — B+A, treatment with «витамины»
            cid = await _add(conn, name="Шохиста Каримова", ago=35, age=29,
                city="Хорезмская", height=168, weight=63, blood="I+",
                phones=[("+998901234524", True, None, True)])
            apt = await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "analysis", "appointment_date": _d(-25), "is_retake": False}, ago=35)
            await _ev(conn, cid=cid, tp="analysis_result",
                p={"previous_event_id": apt, "verdict": "treatment_needed"}, ago=25)
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "treatment", "end_date": _d(5),
                   "short_ru": "витамины + диета", "short_uz": "vitaminlar + dieta",
                   "full_ru": "витамины группы B и железо, диета без сладкого", "full_uz": "B guruhi vitaminlar va temir, shirinliksiz dieta"},
                ago=25, h=14)
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "period_waiting", "expected_date": _d(8)}, ago=10, h=10)

            # 25. Period in 3d + Analysis in 2d — A+B, analysis determines group
            cid = await _add(conn, name="Зебинисо Холматова", ago=20, age=24,
                height=161, weight=54, kids=1,
                phones=[
                    ("+998901234525", True, "zebiniso_kh", True),
                    ("+998931234525", False, None, False),
                ])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "period_waiting", "expected_date": _d(3)}, ago=20, h=10)
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "analysis", "appointment_date": _d(2), "is_retake": False}, ago=15, h=11)

            # ══════════════════════════════════════════════════════
            # Group: IDLE (7) — date-only (no relative suffix), «short» on ❌ only
            # §5: idle shows date only. §12: «short» on negative closures only.
            # ══════════════════════════════════════════════════════

            # 26. 💤 ✅ 💊 — coke finished successfully (no «short»)
            cid = await _add(conn, name="Нозима Ахмедова", ago=60, age=26,
                phones=[("+998901234526", True, None, False)])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "coke_course", "start_date": _d(-51)}, ago=51)
            await _ev(conn, cid=cid, tp="action_completed",
                p={"reason_code": "coke_course_finished"}, ago=30)

            # 27. 💤 ❌ 🧪 — analysis no-show (short: «не пришла»)
            cid = await _add(conn, name="Заррина Маматова", ago=35, age=24,
                phones=[("+998901234527", True, "zarrina_m", True)])
            apt = await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "analysis", "appointment_date": _d(-25), "is_retake": False}, ago=35)
            await _ev(conn, cid=cid, tp="action_cancelled",
                p={"previous_event_id": apt, "reason_code": "no_show",
                   "short_ru": "не пришла, не отвечает", "short_uz": "kelmadi, javob bermadi",
                   "full_ru": "не пришла на приём, звонки без ответа третий день", "full_uz": "qabulga kelmadi, uch kundan beri javob bermaydi"},
                ago=20)

            # 28. 💤 ✅ 🧪 — doctor ok, closed success (no «short»)
            cid = await _add(conn, name="Барно Юнусова", ago=50, age=27,
                prog="surrogate", height=164, weight=57, blood="II+",
                phones=[("+998901234528", True, None, True)])
            apt = await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "analysis", "appointment_date": _d(-40), "is_retake": False}, ago=50)
            await _ev(conn, cid=cid, tp="analysis_submitted",
                p={"previous_event_id": apt, "submitted_at": _d(-40)}, ago=40)
            await _ev(conn, cid=cid, tp="analysis_result",
                p={"previous_event_id": apt, "verdict": "ok"}, ago=35)

            # 29. 💤 ❌ 🔖 — other cancelled (short: «вернулась раньше»)
            cid = await _add(conn, name="Рухшона Мирзаева", ago=45, age=30,
                phones=[("+998901234529", False, None, False)])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "other", "end_date": _d(-20),
                   "short_ru": "уехала к родным", "short_uz": "qarindoshlariga ketdi"},
                ago=35)
            await _ev(conn, cid=cid, tp="action_cancelled",
                p={"reason_code": "other_cancelled",
                   "short_ru": "вернулась, готова снова", "short_uz": "qaytdi, tayyor",
                   "full_ru": "вернулась раньше срока, готова продолжить", "full_uz": "muddatidan oldin qaytdi, davom etishga tayyor"},
                ago=20)

            # 30. 💤 ❌ 🤒 — treatment not done (short: «не лечилась»)
            cid = await _add(conn, name="Дурдона Халилова", ago=30, age=25,
                phones=[("+998901234530", True, None, True)])
            apt = await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "analysis", "appointment_date": _d(-25), "is_retake": False}, ago=30)
            await _ev(conn, cid=cid, tp="analysis_result",
                p={"previous_event_id": apt, "verdict": "treatment_needed"}, ago=25)
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "treatment", "end_date": _d(-15),
                   "short_ru": "мазь по рецепту", "short_uz": "retsept bo'yicha malham"},
                ago=25, h=14)
            await _ev(conn, cid=cid, tp="action_cancelled",
                p={"reason_code": "not_treated",
                   "short_ru": "бросила на 3-й день", "short_uz": "3-kuni tashladi",
                   "full_ru": "бросила лечение на 3-й день, побочные эффекты", "full_uz": "3-kuni davolanishni tashladi, yon ta'sirlar"},
                ago=15)

            # 31. 💤 ❌ 💊 — coke stopped (short: «бросила кок»)
            cid = await _add(conn, name="Хилола Усмонова", ago=55, age=31,
                phones=[("+998901234531", True, "xilola_u", False)])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "coke_course", "start_date": _d(-45)}, ago=45)
            await _ev(conn, cid=cid, tp="action_cancelled",
                p={"reason_code": "stopped_coke",
                   "short_ru": "бросила на 10-й день", "short_uz": "10-kuni tashladi",
                   "full_ru": "бросила курс коков на 10-й день, тошнило", "full_uz": "10-kuni kok kursini tashladi, ko'ngil aynidi"},
                ago=25)

            # 32. 💤 ❌ 💉 — DIF skipped (short: «отложен»)
            cid = await _add(conn, name="Лола Турсунова", ago=70, age=31,
                prog="surrogate",
                phones=[("+998901234532", True, None, False)])
            await _ev(conn, cid=cid, tp="dif_skipped",
                p={"short_ru": "простуда, отложили ДИФ", "short_uz": "shamollash, DIF keyinga",
                   "full_ru": "ДИФ отложен из-за простуды, ждём выздоровления", "full_uz": "shamollash sababli DIF keyinga, tuzalishini kutamiz"},
                ago=15)

            # ══════════════════════════════════════════════════════
            # Finalization (2) — verify filter coverage
            # ══════════════════════════════════════════════════════

            # 33. 🔴 Rejected — doctor rejected
            cid = await _add(conn, name="Дилфуза Назарова", ago=25, age=35,
                height=155, weight=70, blood="Не знаю",
                phones=[("+998901234533", True, None, True)])
            apt = await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "analysis", "appointment_date": _d(-15), "is_retake": False}, ago=25)
            await _ev(conn, cid=cid, tp="analysis_submitted",
                p={"previous_event_id": apt, "submitted_at": _d(-15)}, ago=15)
            await _ev(conn, cid=cid, tp="analysis_result",
                p={"previous_event_id": apt, "verdict": "rejected",
                   "short_ru": "не подходит", "short_uz": "mos kelmaydi",
                   "full_ru": "врач отклонил: хронические заболевания", "full_uz": "vrach rad etdi: surunkali kasalliklar"},
                ago=10)
            await _ev(conn, cid=cid, tp="contact_rejected",
                p={"reason_code": "doctor_reject",
                   "short_ru": "не подходит по здоровью", "short_uz": "sog'lig'i mos kelmaydi"},
                ago=10, h=15)

            # 34. 🏁❌ Not joined — changed her mind
            cid = await _add(conn, name="Гулноза Тураева", ago=30, age=27,
                phones=[("+998901234534", True, "gulnoza_t", True)])
            await _ev(conn, cid=cid, tp="contact_not_joined_program",
                p={"short_ru": "передумала", "short_uz": "fikrini o'zgartirdi",
                   "full_ru": "передумала участвовать в программе", "full_uz": "dasturda ishtirok etishdan voz kechdi"},
                ago=5)

            # ══════════════════════════════════════════════════════
            # In-program (1) — excluded from list, verifies filtering
            # ══════════════════════════════════════════════════════

            # 35. Joined — should NOT appear in list
            cid = await _add(conn, name="Рано Махмудова", ago=100, age=29,
                status="in_program", prog="surrogate",
                phones=[("+998901234535", True, None, True)])
            await _ev(conn, cid=cid, tp="dif_injected",
                p={"date": _d(-50)}, ago=50)
            await _ev(conn, cid=cid, tp="flight_rescheduled",
                p={"new_date": _d(-20)}, ago=25)
            await _ev(conn, cid=cid, tp="flown", p={}, ago=20)
            await _ev(conn, cid=cid, tp="contact_joined_program",
                p={"short_ru": "в программе", "short_uz": "dasturda"}, ago=18)

        # ── Report ──
        rows = await conn.fetch("""
            SELECT
                (SELECT count(*) FROM call_bot.managers WHERE is_active) AS managers,
                (SELECT count(*) FROM call_bot.contacts) AS contacts,
                (SELECT count(*) FROM call_bot.contacts WHERE status != 'in_program') AS visible,
                (SELECT count(*) FROM call_bot.candidate_events) AS events,
                (SELECT count(*) FROM call_bot.contact_phones) AS phones
        """)
        r = dict(rows[0])
        print(f"\n[seed] Done: {r}")
        print(f"[seed] {r['visible']} visible contacts = {(r['visible'] + 4) // 5} pages of 5\n")

        print("Expected list order (S19a hierarchy: NEW → FINAL → DIF → DONOR → ANALYSES → TREATMENT → PERIOD → COKE → OTHER → IDLE):\n")
        groups = [
            ("🆕 NEW (3)", ["Фарида Хасанова 🆕", "Гулчехра Ибрагимова 🆕", "(без имени) 🆕"]),
            ("🎉 FINAL (2)", [
                "Мафтуна Азимова  🎉 через 1 дн. «билеты куплены, завтра»",
                "Дилором Файзиева  🎉 через 3 дн. «Ташкент—Москва UZ101»",
            ]),
            ("💉 DIF (2)", [
                "Зулфия Рахимова  💉 через 8 дн. «клиника Нуроний 10:00»",
                "Нигора Каримова  💉 через 25 дн. + 💊 6/21 «ждём окончания коков»",
            ]),
            ("🥼🥼 DONOR (1)", [
                "Мунира Султанова  🥼🥼 ⚠️ 12 дн. назад",
            ]),
            ("🧪 ANALYSES (4)", [
                "Шахзода Мирзоева  🧪 ⚠️ 4 дн. назад",
                "Сабина Юлдашева  🧪 сегодня",
                "Зебинисо Холматова  🧪 через 2 дн. + 🌙 через 3 дн. (multi)",
                "Дильноза Каримова  🧪 через 5 дн.",
            ]),
            ("🤒 TREATMENT (3)", [
                "Озода Шарипова  🤒 ⚠️ 3 дн. «капельницы 2 недели»",
                "Шохиста Каримова  🤒 через 5 дн. + 🌙 через 8 дн. «витамины + диета»",
                "Зебо Рахматуллаева  🤒 через 7 дн. «курс антибиотиков 3 нед»",
            ]),
            ("🌙 PERIOD (3)", [
                "Мадина Ходжаева  🌙 ⚠️ 10 дн. назад",
                "Шахноза Алиева  🌙 сегодня",
                "Анора Мирзаева  🌙 через 5 дн.",
            ]),
            ("💊 COKE (3)", [
                "Нилуфар Бабаева  💊 21/21 ⚠️ 4 дн. назад",
                "Феруза Алимова  💊 21/21",
                "Севара Ташпулатова  💊 7/21",
            ]),
            ("🔖 OTHER (3)", [
                "Маржона Тошматова  🔖 ⚠️ 5 дн. «свадьба сестры в Бухаре»",
                "Камола Сафарова  🔖 «ГВ ещё 4 месяца» (no date)",
                "Айгуль Насырова  🔖 через 10 дн. «курс массажа от врача»",
            ]),
            ("💤 IDLE (7)", [
                "Дурдона Халилова  💤 ❌ 🤒 «бросила на 3-й день»",
                "Рухшона Мирзаева  💤 ❌ 🔖 «вернулась, готова снова»",
                "Хилола Усмонова  💤 ❌ 💊 «бросила на 10-й день»",
                "Заррина Маматова  💤 ❌ 🧪 «не пришла, не отвечает»",
                "Нозима Ахмедова  💤 ✅ 💊 (no short)",
                "Барно Юнусова  💤 ✅ 🧪 (no short)",
                "Лола Турсунова  💤 ❌ 💉 «простуда, отложили ДИФ»",
            ]),
        ]
        for title, items in groups:
            print(f"  {title}")
            for it in items:
                print(f"    • {it}")
        print(f"\n  🔴 Дилфуза Назарова — rejected")
        print(f"  🏁❌ Гулноза Тураева — not joined")
        print(f"  (excluded) Рано Махмудова — in_program\n")

        print("Verification checklist:")
        print("  [ ] Bold header: <b>🗓 date</b>  <b>5/34</b> + separator")
        print("  [ ] Bold names: <b>Фарида Хасанова</b>")
        print("  [ ] NEW contacts appear FIRST (before FINAL)")
        print("  [ ] Abbreviated months in ↳ lines (апр., мар., июн.)")
        print("  [ ] Relative suffix — future: через N дн.")
        print("  [ ] Relative suffix — today: сегодня")
        print("  [ ] Relative suffix — overdue: ⚠️ N дн. назад")
        print("  [ ] Coke counter: 7/21, 21/21, 21/21 ⚠️ 4 дн. назад")
        print("  [ ] «short» on treatment, other, DIF, flight, idle ❌")
        print("  [ ] No «short» on analyses, period, coke, new, idle ✅")
        print("  [ ] «short» line has 6-space indent (no ↳)")
        print("  [ ] Idle lines: date only, NO relative suffix")
        print("  [ ] Multi-track: 2 ↳ lines (treatment+period, analysis+period)")
        print("  [ ] Pagination: 7 pages, red dead-end buttons with popups")
        print("  [ ] Filter pick → full list keyboard (not overlay)")
        print("  [ ] Filter reset → full list keyboard (not overlay)")
        print("  [ ] Progress counter changes with filter (e.g. 5/12)")
        print("  [ ] Refresh popup: ✅ Обновлено HH:MM (no · separator)")

    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
