#!/usr/bin/env python
# ruff: noqa: T201
"""Seed dev DB with comprehensive test data for all list + card flows.

Run:  .venv/bin/python scripts/seed_dev_s18.py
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


P = tuple[str, bool, str | None, bool]  # phone, has_tg, tg_user, has_wa


async def _add(
    c: asyncpg.Connection, *, name: str | None, ago: int,
    status: str = "hot", age: int | None = None, city: str | None = None,
    prog: str | None = None, height: int | None = None, weight: int | None = None,
    kids: int | None = None, cesar: int | None = None, blood: str | None = None,
    phones: list[P] | None = None,
) -> int:
    at = _at(TODAY - timedelta(days=ago))
    cid: int = await c.fetchval(  # type: ignore[assignment]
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
    return await c.fetchval(  # type: ignore[return-value]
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

            # ══════ Group 0: FINAL — flight_rescheduled ══════

            # 1. Flight in 3 days (full header: height/weight/blood/kids/cesar)
            cid = await _add(conn, name="Дилором Файзиева", ago=90, age=28,
                city="Ташкент", prog="surrogate", height=165, weight=58,
                kids=2, cesar=1, blood="II+",
                phones=[
                    ("+998901234501", True, "dilором_f", True),
                    ("+998931234501", False, None, False),
                ])
            await _ev(conn, cid=cid, tp="dif_injected",
                p={"date": _d(-30)}, ago=30)
            await _ev(conn, cid=cid, tp="flight_rescheduled",
                p={"new_date": _d(3),
                   "short_ru": "Ташкент-Москва", "short_uz": "Toshkent-Moskva",
                   "full_ru": "Рейс UZ101 06:30, терминал 2", "full_uz": "Reys UZ101 06:30, terminal 2"},
                ago=5)

            # 2. Flight tomorrow
            cid = await _add(conn, name="Мафтуна Азимова", ago=120, age=30,
                city="Самаркандская", prog="surrogate", height=170, weight=62,
                kids=3, blood="III+",
                phones=[("+998901234502", True, None, True)])
            await _ev(conn, cid=cid, tp="dif_injected",
                p={"date": _d(-45)}, ago=45)
            await _ev(conn, cid=cid, tp="flight_rescheduled",
                p={"new_date": _d(1),
                   "short_ru": "Рейс подтверждён", "short_uz": "Reys tasdiqlangan",
                   "full_ru": "Билеты куплены, трансфер организован", "full_uz": "Chiptalar sotib olingan, transfer tashkil etilgan"},
                ago=3)

            # ══════ Group 1: DIF — dif_rescheduled ══════

            # 3. DIF in 5 days
            cid = await _add(conn, name="Зулфия Рахимова", ago=60, age=27,
                city="Бухарская", prog="surrogate", height=163, weight=55, blood="I+",
                phones=[("+998901234503", True, "zulfiya_r", False)])
            await _ev(conn, cid=cid, tp="dif_rescheduled",
                p={"new_date": _d(5),
                   "short_ru": "ДИФ запланирован", "short_uz": "DIF rejalashtirilgan",
                   "full_ru": "Клиника Нуроний, 10:00", "full_uz": "Nuroniy klinikasi, 10:00"},
                ago=3)

            # 4. DIF + coke active → A+D visible
            cid = await _add(conn, name="Нигора Каримова", ago=50, age=25,
                city="Навоийская", prog="surrogate", height=160, weight=52,
                kids=1, blood="IV+",
                phones=[("+998901234504", True, None, True)])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "coke_course", "start_date": _d(-5)}, ago=5, h=10)
            await _ev(conn, cid=cid, tp="dif_rescheduled",
                p={"new_date": _d(10),
                   "short_ru": "ДИФ после кока", "short_uz": "DIF kokdan keyin",
                   "full_ru": "Подождать завершения курса Кок", "full_uz": "Kok kursini tugatishni kutish kerak"},
                ago=2)

            # ══════ Group 2: NEW ══════

            # 5. Full profile
            await _add(conn, name="Фарида Хасанова", ago=1, age=24,
                city="Ташкент", height=168, weight=60, kids=1, blood="II-",
                phones=[("+998901234505", True, "farida_kh", True)])

            # 6. Multiple phones
            await _add(conn, name="Гулчехра Ибрагимова", ago=2, age=26,
                city="Андижанская", height=155, weight=48,
                phones=[
                    ("+998901234506", True, None, True),
                    ("+998931234506", False, None, False),
                ])

            # 7. No name, minimal data
            await _add(conn, name=None, ago=3,
                phones=[("+998901234507", False, None, False)])

            # ══════ Group 3: WAITING_DONOR_VERDICT ══════

            # 8. Donor 2nd doctor waiting
            cid = await _add(conn, name="Мунира Султанова", ago=40, age=29,
                city="Ташкент", prog="surrogate_donor", height=162, weight=56,
                kids=2, cesar=1, blood="III-",
                phones=[("+998901234508", True, "munira_s", True)])
            apt = await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "analysis", "appointment_date": _d(-25), "is_retake": False}, ago=30)
            await _ev(conn, cid=cid, tp="analysis_submitted",
                p={"previous_event_id": apt, "submitted_at": _d(-25)}, ago=25)
            await _ev(conn, cid=cid, tp="analysis_result",
                p={"previous_event_id": apt, "verdict": "ok"}, ago=20)

            # ══════ Group 4: ANALYSES ══════

            # 9. Appointment in 5 days
            cid = await _add(conn, name="Дильноза Каримова", ago=10, age=25,
                city="Сурхандарьинская", height=167, weight=59, blood="I-",
                phones=[("+998901234509", True, None, True)])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "analysis", "appointment_date": _d(5), "is_retake": False}, ago=10)

            # 10. Appointment today
            cid = await _add(conn, name="Сабина Юлдашева", ago=8, age=23,
                height=158, weight=50,
                phones=[("+998901234510", False, None, False)])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "analysis", "appointment_date": _d(0), "is_retake": False}, ago=8)

            # 11. Submitted → waiting doctor result
            cid = await _add(conn, name="Гузаль Миркамилова", ago=15, age=27,
                blood="II+", height=164, weight=57,
                phones=[("+998901234511", True, "guzal_m", False)])
            apt = await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "analysis", "appointment_date": _d(-3), "is_retake": False}, ago=15)
            await _ev(conn, cid=cid, tp="analysis_submitted",
                p={"previous_event_id": apt, "submitted_at": _d(-2), "result_date": _d(5)}, ago=2)

            # 12. Retake after cancelled treatment
            cid = await _add(conn, name="Шахзода Мирзоева", ago=30, age=28,
                phones=[("+998901234512", True, None, True)])
            apt = await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "analysis", "appointment_date": _d(-20), "is_retake": False}, ago=30)
            await _ev(conn, cid=cid, tp="analysis_result",
                p={"previous_event_id": apt, "verdict": "treatment_needed"}, ago=20)
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "treatment", "end_date": _d(-5),
                   "short_ru": "мазь", "short_uz": "malham",
                   "full_ru": "мазь на 2 недели по рецепту", "full_uz": "2 hafta retsept bo'yicha malham"},
                ago=20, h=14)
            await _ev(conn, cid=cid, tp="action_cancelled",
                p={"reason_code": "not_treated",
                   "short_ru": "не лечилась", "short_uz": "davolanmadi",
                   "full_ru": "отказалась от лечения, пересдаёт", "full_uz": "davolanishdan voz kechdi, qayta topshiradi"},
                ago=5)
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "analysis", "appointment_date": _d(3), "is_retake": True}, ago=4)

            # ══════ Group 5: TREATMENT ══════

            # 13. Treatment ends in 7 days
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
                   "short_ru": "антибиотики", "short_uz": "antibiotiklar",
                   "full_ru": "курс антибиотиков 3 недели", "full_uz": "3 hafta antibiotik kursi"},
                ago=22, h=14)

            # 14. Treatment overdue + extended once
            cid = await _add(conn, name="Озода Шарипова", ago=40, age=31,
                city="Кашкадарьинская", height=172, weight=68, cesar=2,
                phones=[("+998901234514", True, "ozoda_sh", True)])
            apt = await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "analysis", "appointment_date": _d(-30), "is_retake": False}, ago=40)
            await _ev(conn, cid=cid, tp="analysis_result",
                p={"previous_event_id": apt, "verdict": "treatment_needed"}, ago=28)
            tr = await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "treatment", "end_date": _d(-10),
                   "short_ru": "капельницы", "short_uz": "tomchilatish",
                   "full_ru": "капельницы две недели", "full_uz": "ikki hafta tomchilatish"},
                ago=28, h=14)
            await _ev(conn, cid=cid, tp="action_extended",
                p={"previous_event_id": tr, "new_end_date": _d(-3),
                   "short_ru": "продлили на неделю", "short_uz": "bir hafta uzaytirildi",
                   "full_ru": "продлили ещё на неделю — не долечилась", "full_uz": "yana bir hafta — davolanish tugallanmagan"},
                ago=10)

            # ══════ Group 6: WAITING_PERIOD ══════

            # 15. Expected in 5 days
            cid = await _add(conn, name="Анора Мирзаева", ago=12, age=26,
                height=160, weight=53, blood="I+",
                phones=[("+998901234515", True, None, False)])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "period_waiting", "expected_date": _d(5)}, ago=12)

            # 16. Expected today
            cid = await _add(conn, name="Шахноза Алиева", ago=14, age=24,
                phones=[("+998901234516", False, None, False)])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "period_waiting", "expected_date": _d(0)}, ago=14)

            # 17. Overdue 10 days
            cid = await _add(conn, name="Мадина Ходжаева", ago=20, age=29,
                city="Ферганская", height=156, weight=50,
                phones=[("+998901234517", True, "madina_kh", True)])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "period_waiting", "expected_date": _d(-10)}, ago=20)

            # ══════ Group 7: COKE ══════

            # 18. Coke day 7
            cid = await _add(conn, name="Севара Ташпулатова", ago=25, age=27,
                height=163, weight=55, blood="IV-",
                phones=[("+998901234518", True, None, True)])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "period_waiting", "expected_date": _d(-12)}, ago=25, h=10)
            await _ev(conn, cid=cid, tp="action_completed",
                p={"reason_code": "period_started"}, ago=7, h=10)
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "coke_course", "start_date": _d(-6)}, ago=7, h=11)

            # 19. Coke day 21
            cid = await _add(conn, name="Феруза Алимова", ago=45, age=30,
                phones=[("+998901234519", True, "feruza_a", False)])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "coke_course", "start_date": _d(-20)}, ago=21)

            # 20. Coke overdue (day 25) + extended once
            cid = await _add(conn, name="Нилуфар Бабаева", ago=50, age=28,
                phones=[("+998901234520", True, None, True)])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "coke_course", "start_date": _d(-24)}, ago=25)
            await _ev(conn, cid=cid, tp="coke_extended",
                p={"start_date": _d(-3)}, ago=4)

            # ══════ Group 8: OTHER (CardMode=OTHER_ACTIVE) ══════

            # 21. Other ends in 10 days
            cid = await _add(conn, name="Айгуль Насырова", ago=15, age=25,
                city="Ташкент", height=169, weight=62,
                phones=[("+998901234521", True, "aygul_n", True)])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "other", "end_date": _d(10),
                   "short_ru": "массаж", "short_uz": "massaj",
                   "full_ru": "курс массажа по рекомендации врача", "full_uz": "vrach tavsiyasi bo'yicha massaj kursi"},
                ago=15)

            # 22. Other overdue 5 days
            cid = await _add(conn, name="Маржона Тошматова", ago=20, age=32,
                phones=[("+998901234522", False, None, False)])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "other", "end_date": _d(-5),
                   "short_ru": "на свадьбе", "short_uz": "to'yda",
                   "full_ru": "уехала на свадьбу в деревню", "full_uz": "qishloqqa to'yga ketgan"},
                ago=20)

            # ══════ Group 9: IDLE ══════

            # 23. Coke finished
            cid = await _add(conn, name="Нозима Ахмедова", ago=60, age=26,
                phones=[("+998901234523", True, None, False)])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "coke_course", "start_date": _d(-51)}, ago=51)
            await _ev(conn, cid=cid, tp="action_completed",
                p={"reason_code": "coke_course_finished"}, ago=30)

            # 24. Analysis no-show
            cid = await _add(conn, name="Заррина Маматова", ago=35, age=24,
                phones=[("+998901234524", True, "zarrina_m", True)])
            apt = await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "analysis", "appointment_date": _d(-25), "is_retake": False}, ago=35)
            await _ev(conn, cid=cid, tp="action_cancelled",
                p={"previous_event_id": apt, "reason_code": "no_show",
                   "short_ru": "не пришла", "short_uz": "kelmadi",
                   "full_ru": "не пришла на приём, звонки без ответа", "full_uz": "qabulga kelmadi, qo'ng'iroqlarga javob bermadi"},
                ago=20)

            # 25. Track B doctor ok (closed_success) — idle
            cid = await _add(conn, name="Барно Юнусова", ago=50, age=27,
                prog="surrogate", height=164, weight=57, blood="II+",
                phones=[("+998901234540", True, None, True)])
            apt = await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "analysis", "appointment_date": _d(-40), "is_retake": False}, ago=50)
            await _ev(conn, cid=cid, tp="analysis_submitted",
                p={"previous_event_id": apt, "submitted_at": _d(-40)}, ago=40)
            await _ev(conn, cid=cid, tp="analysis_result",
                p={"previous_event_id": apt, "verdict": "ok",
                   "short_ru": "анализы в норме", "short_uz": "tahlillar normada"}, ago=35)

            # 26. Other done (closed_success) — idle
            cid = await _add(conn, name="Саодат Тургунова", ago=40, age=29,
                phones=[("+998901234541", True, None, False)])
            oth = await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "other", "end_date": _d(-15),
                   "short_ru": "болеет", "short_uz": "kasal",
                   "full_ru": "грипп, постельный режим", "full_uz": "gripp, to'shak rejimi"},
                ago=30)
            await _ev(conn, cid=cid, tp="action_completed",
                p={"previous_event_id": oth, "reason_code": "done"}, ago=15)

            # 27. Other cancelled — idle
            cid = await _add(conn, name="Рухшона Мирзаева", ago=45, age=30,
                phones=[("+998901234542", False, None, False)])
            oth = await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "other", "end_date": _d(-20),
                   "short_ru": "уехала", "short_uz": "ketgan"},
                ago=35)
            await _ev(conn, cid=cid, tp="action_cancelled",
                p={"previous_event_id": oth, "reason_code": "other_cancelled",
                   "short_ru": "вернулась раньше", "short_uz": "erta qaytdi",
                   "full_ru": "вернулась раньше срока", "full_uz": "muddatidan oldin qaytdi"},
                ago=20)

            # 28. Period cancelled — idle
            cid = await _add(conn, name="Дурдона Халилова", ago=30, age=25,
                phones=[("+998901234543", True, None, True)])
            per = await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "period_waiting", "expected_date": _d(-20)}, ago=30)
            await _ev(conn, cid=cid, tp="action_cancelled",
                p={"previous_event_id": per, "reason_code": "period_cancelled",
                   "short_ru": "отмена", "short_uz": "bekor qilindi"}, ago=18)

            # 29. Coke stopped — idle
            cid = await _add(conn, name="Хилола Усмонова", ago=55, age=31,
                phones=[("+998901234544", True, "xilola_u", False)])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "coke_course", "start_date": _d(-45)}, ago=45)
            await _ev(conn, cid=cid, tp="action_cancelled",
                p={"reason_code": "stopped_coke",
                   "short_ru": "бросила кок", "short_uz": "kokni tashladi",
                   "full_ru": "бросила курс на 10-й день", "full_uz": "10-kun kursni tashladi"},
                ago=25)

            # ══════ FINALIZATION — REJECTED ══════

            # 30. Doctor rejected
            cid = await _add(conn, name="Дилфуза Назарова", ago=25, age=35,
                height=155, weight=70, blood="Не знаю",
                phones=[("+998901234525", True, None, True)])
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
                   "short_ru": "не подходит по здоровью", "short_uz": "sog'lig'i mos kelmaydi",
                   "full_ru": "отклонена врачом на первом приёме", "full_uz": "birinchi qabulda vrach tomonidan rad etilgan"},
                ago=10, h=15)

            # ══════ FINALIZATION — NOT_JOINED ══════

            # 31. Changed her mind
            cid = await _add(conn, name="Гулноза Тураева", ago=30, age=27,
                phones=[("+998901234526", True, "gulnoza_t", True)])
            await _ev(conn, cid=cid, tp="contact_not_joined_program",
                p={"short_ru": "передумала", "short_uz": "fikrini o'zgartirdi",
                   "full_ru": "передумала участвовать в программе", "full_uz": "dasturda ishtirok etishdan voz kechdi"},
                ago=5)

            # ══════ FINALIZATION — ARCHIVED ══════

            # 32. Archived
            cid = await _add(conn, name="Хуршида Норматова", ago=50, age=33,
                status="archived",
                phones=[("+998901234527", False, None, False)])
            await _ev(conn, cid=cid, tp="contact_archived",
                p={"short_ru": "не выходит на связь", "short_uz": "aloqaga chiqmayapti",
                   "full_ru": "три недели не отвечает на звонки и сообщения", "full_uz": "uch hafta qo'ng'iroq va xabarlarga javob bermayapti"},
                ago=10)

            # ══════ MULTI-TRACK ══════

            # 33. Period + Analysis (A+B)
            cid = await _add(conn, name="Зебинисо Холматова", ago=20, age=24,
                height=161, weight=54, kids=1,
                phones=[
                    ("+998901234528", True, "zebiniso_kh", True),
                    ("+998931234528", False, None, False),
                ])
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "period_waiting", "expected_date": _d(3)}, ago=20, h=10)
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "analysis", "appointment_date": _d(2), "is_retake": False}, ago=15, h=11)

            # 34. Treatment + Period (A+B)
            cid = await _add(conn, name="Шохиста Каримова", ago=35, age=29,
                city="Хорезмская", height=168, weight=63, blood="I+",
                phones=[("+998901234529", True, None, True)])
            apt = await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "analysis", "appointment_date": _d(-25), "is_retake": False}, ago=35)
            await _ev(conn, cid=cid, tp="analysis_result",
                p={"previous_event_id": apt, "verdict": "treatment_needed"}, ago=25)
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "treatment", "end_date": _d(5),
                   "short_ru": "витамины", "short_uz": "vitaminlar",
                   "full_ru": "витамины и диета", "full_uz": "vitaminlar va dieta"},
                ago=25, h=14)
            await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "period_waiting", "expected_date": _d(8)}, ago=10, h=10)

            # ══════ Track D special ══════

            # 35. DIF skipped
            cid = await _add(conn, name="Лола Турсунова", ago=70, age=31,
                prog="surrogate",
                phones=[("+998901234530", True, None, False)])
            await _ev(conn, cid=cid, tp="dif_skipped",
                p={"short_ru": "отложен", "short_uz": "keyinga qoldirildi",
                   "full_ru": "ДИФ отложен из-за простуды", "full_uz": "shamollash sababli DIF keyinga qoldirildi"},
                ago=15)

            # 36. DIF injected, no flight yet
            cid = await _add(conn, name="Адиба Нурматова", ago=80, age=28,
                city="Наманганская", prog="surrogate",
                phones=[("+998901234531", True, "adiba_n", True)])
            await _ev(conn, cid=cid, tp="dif_injected",
                p={"date": _d(-20)}, ago=20)

            # 37. Not flown (flight cancelled)
            cid = await _add(conn, name="Нафиса Абдуллаева", ago=100, age=26,
                prog="surrogate", height=165, weight=58,
                phones=[("+998901234545", True, None, True)])
            await _ev(conn, cid=cid, tp="dif_injected",
                p={"date": _d(-60)}, ago=60)
            await _ev(conn, cid=cid, tp="flight_rescheduled",
                p={"new_date": _d(-30)}, ago=35)
            await _ev(conn, cid=cid, tp="not_flown",
                p={"short_ru": "рейс отменён", "short_uz": "reys bekor qilindi",
                   "full_ru": "рейс отменён из-за погоды, ждёт новый", "full_uz": "ob-havo sababli reys bekor qilindi, yangi kutmoqda"},
                ago=30)

            # ══════ DONOR VERDICT flows ══════

            # 38. Donor verdict OK → Track B closed_success
            cid = await _add(conn, name="Зарина Кодирова", ago=60, age=28,
                prog="surrogate_donor", height=163, weight=55, blood="II+",
                phones=[("+998901234546", True, None, True)])
            apt = await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "analysis", "appointment_date": _d(-45), "is_retake": False}, ago=55)
            await _ev(conn, cid=cid, tp="analysis_submitted",
                p={"previous_event_id": apt, "submitted_at": _d(-45)}, ago=45)
            ok_ev = await _ev(conn, cid=cid, tp="analysis_result",
                p={"previous_event_id": apt, "verdict": "ok"}, ago=40)
            await _ev(conn, cid=cid, tp="analysis_donor_result",
                p={"previous_event_id": ok_ev, "verdict": "ok"}, ago=30)

            # 39. Donor verdict rejected → closed_success with donor note
            cid = await _add(conn, name="Мохира Рашидова", ago=65, age=30,
                prog="surrogate_donor", height=170, weight=64,
                phones=[("+998901234547", True, "mohira_r", False)])
            apt = await _ev(conn, cid=cid, tp="action_scheduled",
                p={"kind": "analysis", "appointment_date": _d(-50), "is_retake": False}, ago=60)
            await _ev(conn, cid=cid, tp="analysis_submitted",
                p={"previous_event_id": apt, "submitted_at": _d(-50)}, ago=50)
            ok_ev = await _ev(conn, cid=cid, tp="analysis_result",
                p={"previous_event_id": apt, "verdict": "ok"}, ago=45)
            await _ev(conn, cid=cid, tp="analysis_donor_result",
                p={"previous_event_id": ok_ev, "verdict": "rejected",
                   "short_ru": "донор не подходит", "short_uz": "donor mos kelmaydi",
                   "full_ru": "донор отклонён по результатам обследования", "full_uz": "donor tekshiruv natijalari bo'yicha rad etildi"},
                ago=35)

            # ══════ JOINED (excluded from list) ══════

            # 40. Joined via flown
            cid = await _add(conn, name="Рано Махмудова", ago=100, age=29,
                status="in_program", prog="surrogate",
                phones=[("+998901234532", True, None, True)])
            await _ev(conn, cid=cid, tp="dif_injected",
                p={"date": _d(-50)}, ago=50)
            await _ev(conn, cid=cid, tp="flight_rescheduled",
                p={"new_date": _d(-20)}, ago=25)
            await _ev(conn, cid=cid, tp="flown", p={}, ago=20)
            await _ev(conn, cid=cid, tp="contact_joined_program",
                p={"short_ru": "в программе", "short_uz": "dasturda"}, ago=18)

            # 41. Returned to queue
            cid = await _add(conn, name="Камила Бахтиёровна", ago=90, status="warm", age=25,
                phones=[("+998901234533", True, None, False)])
            await _ev(conn, cid=cid, tp="contact_returned_to_queue",
                p={"short_ru": "передумала", "short_uz": "fikrini o'zgartirdi",
                   "full_ru": "вернули в обзвон по просьбе", "full_uz": "iltimosiga ko'ra qayta qo'ng'iroqqa qaytarildi"},
                ago=5)

        # Report
        rows = await conn.fetch("""
            SELECT
                (SELECT count(*) FROM call_bot.managers) AS managers,
                (SELECT count(*) FROM call_bot.contacts) AS contacts,
                (SELECT count(*) FROM call_bot.candidate_events) AS events,
                (SELECT count(*) FROM call_bot.contact_phones) AS phones
        """)
        print(f"[seed] {dict(rows[0])}")
        for r in await conn.fetch(
            "SELECT id, name, status, program_type FROM call_bot.contacts ORDER BY id"
        ):
            d = dict(r)
            print(f"  #{d['id']:2d} {d['name'] or '(no name)':30s} {d['status']:10s} {d['program_type'] or '-'}")

    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
