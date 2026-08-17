"""T13 — F2-68 case-1: the ask package carries her analyses when they exist.

Owner 2026-07-26 («запиши: если предварительные анализы были»): when the girl
HAS submitted analyses by ask time, ANY doctor-bound question about her — a
scout «можно ей …?» included, transition decided or not — carries them ALL
beside the pinned card + passport, plus the prior doctor's conclusion verbatim
when one exists. That is the SAME package case-3 forwards.

No analyses on hand → card + passport only: the original case-1 shape, pinned
here first so the change is provably scoped.

The doctor-side view is IDENTICAL for a scout ask and a decided transition; the
difference is manager-side only (the program changes on a confirmed switch).
"""

from __future__ import annotations

from unittest.mock import AsyncMock

import asyncpg
import pytest

from apps.doctor.adapters.doctor_link import BoardDoctorDispatcher
from apps.doctor.config import DoctorGroupConfig, DoctorRegistry, DutyRow
from apps.doctor.models.enums import DoctorDutyKind, DoctorGroupLabel
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from apps.doctor.services.board_service import PostedFile
from libs.doctor_link import QuestionAsk
from libs.lab_link import CollectedFile, CollectedSet, CollectedSlot

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


def _registry(doctor_id: int) -> DoctorRegistry:
    return DoctorRegistry(
        groups=(
            DoctorGroupConfig(
                group_db_id=1, tg_group_id=-100, label=DoctorGroupLabel.DOCTOR_1
            ),
        ),
        duties=(
            DutyRow(
                duty_id=1,
                doctor_id=doctor_id,
                doctor_telegram_id=555,
                doctor_full_name="Dr",
                duty=DoctorDutyKind("surrogate_verdict"),
                group_db_id=1,
                tg_group_id=-100,
                is_primary=True,
            ),
        ),
    )


def _cs(send_id: int = 10) -> CollectedSet:
    """Two submissions of the ACTIVE cycle — an ultrasound and a blood panel."""
    return CollectedSet(
        send_id=send_id,
        program="surrogate",
        passport_file_id="p",
        passport_name=None,
        slots=(
            CollectedSlot(
                slot_id="uzi",
                label_ru="УЗИ",
                kind="ultrasound",
                is_document=False,
                form_date=None,
                conclusion="норма",
                recommendation=None,
                has_finding=False,
                parameters=(),
                files=(
                    CollectedFile(
                        file_id="uzi-1",
                        file_kind="photo",
                        size_bytes=None,
                        gs_uri=None,
                    ),
                ),
            ),
            CollectedSlot(
                slot_id="blood",
                label_ru="Кровь",
                kind="analysis",
                is_document=False,
                form_date=None,
                conclusion=None,
                recommendation=None,
                has_finding=False,
                parameters=(),
                files=(
                    CollectedFile(
                        file_id="blood-1",
                        file_kind="document",
                        size_bytes=None,
                        gs_uri=None,
                    ),
                ),
            ),
        ),
    )


async def _seed(pool: asyncpg.Pool) -> tuple[int, int]:
    contact_id: int = await pool.fetchval(
        "INSERT INTO call_bot.contacts (name) VALUES ('Girl') RETURNING id"
    )
    doctor_id: int = await pool.fetchval(
        "INSERT INTO call_bot.doctor_partners (full_name, medical_role, telegram_id) "
        "VALUES ('Dr', 'gynecologist', 555) RETURNING id"
    )
    # ф5а §4.9: the group the registry routes under must exist (FK).
    await pool.execute(
        "INSERT INTO call_bot.doctor_groups (id, tg_group_id, label) "
        "OVERRIDING SYSTEM VALUE VALUES (1, -100, 'doctor_1') "
        "ON CONFLICT DO NOTHING"
    )
    return contact_id, doctor_id


def _dispatcher(
    pool: asyncpg.Pool, registry: DoctorRegistry
) -> tuple[BoardDoctorDispatcher, AsyncMock, AsyncMock]:
    reader = AsyncMock()
    reader.collected_set.return_value = _cs()
    board = AsyncMock()
    board.open_question_surface.return_value = 777
    delivery = AsyncMock()
    delivery.deliver.return_value = [
        PostedFile(file_id="f", kind="document", caption="", message_id=1)
    ]
    disp = BoardDoctorDispatcher(
        registry=registry,
        reader=reader,
        case_repo=DoctorCaseRepository(pool),
        board=board,
        delivery=delivery,
        sender=AsyncMock(),
        delivered=AsyncMock(),
    )
    return disp, board, delivery


def _ask(contact_id: int, **over: object) -> QuestionAsk:
    base: dict[str, object] = {
        "contact_id": contact_id,
        "program": "surrogate",
        "text_ru": "можно ли её в сурмаму?",
        "sender_name": "Аня",
        "sender_id": 42,
        "girl_name": "Girl",
        "manager": "Аня",
        "passport_file_id": "p",
    }
    base.update(over)
    return QuestionAsk(**base)  # type: ignore[arg-type]


async def test_with_no_analyses_the_package_is_card_and_passport_only(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    """The original case-1 shape, pinned so the change below is provably
    scoped: no collected set is read, nothing extra is delivered."""
    contact_id, doctor_id = await _seed(db_pool)
    disp, board, delivery = _dispatcher(db_pool, _registry(doctor_id))

    await disp.ask_question(_ask(contact_id))

    board.open_question_surface.assert_awaited_once()
    delivery.deliver.assert_not_awaited()


async def test_with_a_collected_set_every_submission_rides_along(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    contact_id, doctor_id = await _seed(db_pool)
    disp, board, delivery = _dispatcher(db_pool, _registry(doctor_id))

    await disp.ask_question(_ask(contact_id, send_id=10))

    delivery.deliver.assert_awaited_once()
    messages = delivery.deliver.await_args.kwargs["messages"]
    posted_files = [item.file_id for m in messages for item in m.items]
    # Owner 2026-08-17 (the silent pack): analyses ride first, УЗИ after.
    assert posted_files == ["blood-1", "uzi-1"]
    # ...into the question's own topic, not a new case surface.
    assert delivery.deliver.await_args.kwargs["thread_id"] == 777
    board.open_case_surface.assert_not_awaited()


async def test_the_prior_conclusion_rides_verbatim_when_one_exists(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    contact_id, doctor_id = await _seed(db_pool)
    disp, _board, delivery = _dispatcher(db_pool, _registry(doctor_id))

    await disp.ask_question(
        _ask(contact_id, send_id=10, supplement="Заключение 1-го врача: подходит")
    )

    captions = [m.caption for m in delivery.deliver.await_args.kwargs["messages"]]
    assert "Заключение 1-го врача: подходит" in captions


async def test_a_scout_ask_and_a_decided_transition_look_identical(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    """The doctor sees the same package either way — the difference between a
    scout ask and a confirmed switch is manager-side (the program moves only on
    a confirmed switch), never in what he receives."""
    scout_id, doctor_id = await _seed(db_pool)
    decided_id: int = await db_pool.fetchval(
        "INSERT INTO call_bot.contacts (name) VALUES ('Girl2') RETURNING id"
    )
    disp, _board, delivery = _dispatcher(db_pool, _registry(doctor_id))

    await disp.ask_question(_ask(scout_id, send_id=10))
    scout = delivery.deliver.await_args.kwargs["messages"]

    await disp.ask_question(_ask(decided_id, send_id=10))
    decided = delivery.deliver.await_args.kwargs["messages"]

    assert scout == decided
