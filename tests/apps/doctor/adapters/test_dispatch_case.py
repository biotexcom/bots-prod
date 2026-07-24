"""BoardDoctorDispatcher.dispatch_case — routing, idempotency, mis-seed (real PG)."""

from __future__ import annotations

from unittest.mock import AsyncMock

import asyncpg
import pytest

from apps.doctor.adapters.doctor_link import BoardDoctorDispatcher
from apps.doctor.config import DoctorGroupConfig, DoctorRegistry, DutyRow
from apps.doctor.models.enums import DoctorDutyKind, DoctorGroupLabel, RoundKind
from apps.doctor.models.snapshot import CaseHeader, CaseRound
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from apps.doctor.services.board_service import CaseSurface, PostedFile
from libs.doctor_link import (
    DoctorCaseNotFoundError,
    DoctorNotConfiguredError,
    QuestionAsk,
)
from libs.lab_link import CollectedSet, CollectedSlot
from libs.models.enums import SpeakerRole
from libs.telegram.speech import compose_relayed_speech

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


def _registry(doctor_id: int, duty: str = "surrogate_verdict") -> DoctorRegistry:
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
                duty=DoctorDutyKind(duty),
                group_db_id=1,
                tg_group_id=-100,
                is_primary=True,
            ),
        ),
    )


def _cs(send_id: int = 10) -> CollectedSet:
    slot = CollectedSlot(
        slot_id="blood",
        label_ru="Кровь",
        kind="analysis",
        is_document=False,
        form_date=None,
        conclusion=None,
        recommendation=None,
        has_finding=False,
        parameters=(),
        files=(),
    )
    return CollectedSet(
        send_id=send_id,
        program="surrogate",
        passport_file_id="p",
        passport_name=None,
        slots=(slot,),
    )


async def _seed(pool: asyncpg.Pool) -> tuple[int, int]:
    contact_id = await pool.fetchval(
        "INSERT INTO call_bot.contacts (name) VALUES ('Girl') RETURNING id"
    )
    doctor_id = await pool.fetchval(
        "INSERT INTO call_bot.doctor_partners (full_name, medical_role, telegram_id) "
        "VALUES ('Dr', 'gynecologist', 555) RETURNING id"
    )
    # ф5а §4.9: dispatch_case now writes doctor_cases.group_db_id (FK) — the
    # group the registry routes under (group_db_id=1) must exist.
    await pool.execute(
        "INSERT INTO call_bot.doctor_groups (id, tg_group_id, label) "
        "OVERRIDING SYSTEM VALUE VALUES (1, -100, 'doctor_1') "
        "ON CONFLICT DO NOTHING"
    )
    return contact_id, doctor_id


def _dispatcher(
    pool: asyncpg.Pool, registry: DoctorRegistry
) -> tuple[BoardDoctorDispatcher, AsyncMock]:
    reader = AsyncMock()
    reader.collected_set.return_value = _cs()
    board = AsyncMock()
    board.open_case_surface.return_value = CaseSurface(
        board_mid=100, thread_id=500, topic_card_mid=200
    )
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
    return disp, board


async def test_surrogate_donor_routes_to_doctor_1(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    contact_id, doctor_id = await _seed(db_pool)
    disp, board = _dispatcher(db_pool, _registry(doctor_id, "surrogate_verdict"))
    result = await disp.dispatch_case(
        contact_id=contact_id,
        program="surrogate_donor",
        send_id=10,
        girl_name="Girl",
        manager="A",
    )
    assert result.duty == "surrogate_verdict"
    assert result.round_no == 1
    assert result.slots == (("blood", "Кровь"),)
    board.open_case_surface.assert_awaited_once()


async def test_pure_donor_routes_to_donor_verdict(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    contact_id, doctor_id = await _seed(db_pool)
    disp, _ = _dispatcher(db_pool, _registry(doctor_id, "donor_verdict"))
    result = await disp.dispatch_case(
        contact_id=contact_id,
        program="donor",
        send_id=10,
        girl_name="Girl",
        manager=None,
    )
    assert result.duty == "donor_verdict"


async def test_empty_registry_raises_not_configured(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    contact_id, _ = await _seed(db_pool)
    empty = DoctorRegistry(groups=(), duties=())
    disp, board = _dispatcher(db_pool, empty)
    with pytest.raises(DoctorNotConfiguredError):
        await disp.dispatch_case(
            contact_id=contact_id,
            program="surrogate",
            send_id=10,
            girl_name="Girl",
            manager=None,
        )
    board.open_case_surface.assert_not_called()


async def test_duty_group_missing_raises_not_configured(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    # Registry drift: a primary duty points at a group that is not in `groups`
    # (deactivated/removed while the duty row survives). `primary_for` finds the
    # holder but `config_for` returns None — the second seatbelt must raise the
    # clean DoctorNotConfiguredError, not crash later in open_case_surface.
    contact_id, doctor_id = await _seed(db_pool)
    drifted = DoctorRegistry(
        groups=(),  # the duty's group is gone
        duties=(
            DutyRow(
                duty_id=1,
                doctor_id=doctor_id,
                doctor_telegram_id=555,
                doctor_full_name="Dr",
                duty=DoctorDutyKind.SURROGATE_VERDICT,
                group_db_id=1,
                tg_group_id=-999,
                is_primary=True,
            ),
        ),
    )
    disp, board = _dispatcher(db_pool, drifted)
    with pytest.raises(DoctorNotConfiguredError, match="no active group"):
        await disp.dispatch_case(
            contact_id=contact_id,
            program="surrogate",
            send_id=10,
            girl_name="Girl",
            manager=None,
        )
    board.open_case_surface.assert_not_called()


async def test_repeat_send_id_returns_without_reposting(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    contact_id, doctor_id = await _seed(db_pool)
    disp, board = _dispatcher(db_pool, _registry(doctor_id))
    first = await disp.dispatch_case(
        contact_id=contact_id,
        program="surrogate",
        send_id=10,
        girl_name="Girl",
        manager="A",
    )
    # the mocked board never persisted the round — simulate what the real
    # record_round writes so the idempotency guard has something to find.
    await DoctorCaseRepository(db_pool).apply_to_snapshot(
        first.case_id,
        lambda s: s.model_copy(
            update={"rounds": [CaseRound(no=1, kind=RoundKind.PRIMARY, send_id=10)]}
        ),
    )
    board.open_case_surface.reset_mock()
    again = await disp.dispatch_case(
        contact_id=contact_id,
        program="surrogate",
        send_id=10,
        girl_name="Girl",
        manager="A",
    )
    assert again.case_id == first.case_id and again.round_no == first.round_no
    board.open_case_surface.assert_not_called()  # no re-post


async def test_dispatcher_posts_named_reply() -> None:
    """f7 Clarify 5: deliver_manager_message posts the named message into the
    girl's case topic via the GroupSender, natively quoting the anchor."""
    from unittest.mock import AsyncMock, MagicMock

    from apps.doctor.adapters.doctor_link import BoardDoctorDispatcher
    from libs.doctor_link import DoctorCaseNotFoundError

    registry = MagicMock()
    holder = MagicMock(doctor_id=10, group_db_id=1, tg_group_id=-100_1)
    registry.primary_for.return_value = holder
    cfg = MagicMock(tg_group_id=-100_1)
    registry.config_for.return_value = cfg
    case_repo = AsyncMock()
    case = MagicMock(id=11, topic_thread_id=42)
    case_repo.by_contact_and_doctor.return_value = case
    board = AsyncMock()
    sender = AsyncMock()
    sender.send_message.return_value = MagicMock(message_id=909)
    dispatcher = BoardDoctorDispatcher(
        registry=registry,
        reader=AsyncMock(),
        case_repo=case_repo,
        board=board,
        delivery=AsyncMock(),
        sender=sender,
        delivered=AsyncMock(),
    )
    posted = await dispatcher.deliver_manager_message(
        contact_id=101,
        duty="surrogate_verdict",
        text_ru="Когда роды были?",
        sender_name="Дана",
        reply_to_message_id=777,
    )
    assert posted == 909
    kw = sender.send_message.await_args.kwargs
    # F2-45: the named message is composed speech (👩‍💼 default = a manager) and
    # the group send must declare HTML for the bold name to render.
    assert kw["text"] == compose_relayed_speech(
        SpeakerRole.MANAGER, "Дана", "Когда роды были?"
    )
    assert kw["parse_mode"] == "HTML"
    assert kw["reply_parameters"].message_id == 777
    assert kw["message_thread_id"] == 42

    # no case for the duty → the lookup error the tool maps to a refusal
    case_repo.by_contact_and_doctor.return_value = None
    import pytest as _pytest

    with _pytest.raises(DoctorCaseNotFoundError):
        await dispatcher.deliver_manager_message(
            contact_id=101,
            duty="surrogate_verdict",
            text_ru="x",
            sender_name="Дана",
        )


async def test_deliver_manager_message_records_manager_msg() -> None:
    # f8b row 16 writer 3: the delivered manager message writes one
    # MANAGER_MSG ref (and a FILE ref when a file rode along).
    from unittest.mock import AsyncMock, MagicMock

    from apps.doctor.adapters.doctor_link import BoardDoctorDispatcher
    from libs.flows.delivered_refs import DeliveredKind, DeliveredRefsRepo

    registry = MagicMock()
    holder = MagicMock(doctor_id=10, group_db_id=1, tg_group_id=-100_1)
    registry.primary_for.return_value = holder
    registry.config_for.return_value = MagicMock(tg_group_id=-100_1)
    case_repo = AsyncMock()
    case_repo.by_contact_and_doctor.return_value = MagicMock(id=11, topic_thread_id=42)
    sender = AsyncMock()
    sender.send_message.return_value = MagicMock(message_id=909)
    sender.send_photo.return_value = MagicMock(message_id=908)
    delivered = AsyncMock(spec=DeliveredRefsRepo)
    dispatcher = BoardDoctorDispatcher(
        registry=registry,
        reader=AsyncMock(),
        case_repo=case_repo,
        board=AsyncMock(),
        delivery=AsyncMock(),
        sender=sender,
        delivered=delivered,
    )
    await dispatcher.deliver_manager_message(
        contact_id=101,
        duty="surrogate_verdict",
        text_ru="Когда роды были?",
        sender_name="Дана",
        files=[("f-1", "photo")],
        sender_id=4001,
    )
    assert delivered.record.await_count == 2
    file_kw = delivered.record.await_args_list[0].kwargs
    assert file_kw["kind"] is DeliveredKind.FILE
    assert file_kw["message_id"] == 908
    assert file_kw["ref"] == {
        "file_id": "f-1",
        "case_id": 11,
        "file_no": None,
        "label": "photo",
    }
    msg_kw = delivered.record.await_args_list[1].kwargs
    assert msg_kw["kind"] is DeliveredKind.MANAGER_MSG
    assert msg_kw["message_id"] == 909
    assert msg_kw["thread_id"] == 42
    assert msg_kw["ref"] == {"sender_id": 4001, "event_id": None}


async def test_ask_question_scene_1_births_the_question_surface(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    # f9 §4.3 scene 1: no header yet → the question surface is born, the
    # question rides in as a plain named message, the sweep hold goes on.
    contact_id, doctor_id = await _seed(db_pool)
    disp, board = _dispatcher(db_pool, _registry(doctor_id))
    board.open_question_surface.return_value = 777

    posted = await disp.ask_question(
        QuestionAsk(
            contact_id=contact_id,
            program="surrogate",
            text_ru="можно ли её в сурмаму?",
            sender_name="Аня",
            sender_id=42,
            girl_name="Girl",
            manager="Аня",
            passport_file_id=None,
        )
    )

    board.open_question_surface.assert_awaited_once()
    assert board.open_question_surface.await_args.kwargs["program"] == "surrogate"
    board.ensure_topic.assert_not_awaited()
    assert posted

    repo = DoctorCaseRepository(db_pool)
    case = await repo.by_contact_and_doctor(contact_id, doctor_id)
    assert case is not None
    assert case.pending_question is True


async def test_ask_question_scene_2_rides_the_existing_topic(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    # f9 §4.3 scene 2: a header already exists → NO birth, NO board post, NO
    # title edit; the question is just delivered into the live topic.
    contact_id, doctor_id = await _seed(db_pool)
    repo = DoctorCaseRepository(db_pool)
    case = await repo.get_or_create(
        contact_id=contact_id, doctor_id=doctor_id, group_db_id=1
    )
    await repo.apply_to_snapshot(
        case.id,
        lambda s: s.model_copy(
            update={
                "header": CaseHeader(
                    passport_file_id="p",
                    program="surrogate",
                    girl_name="Girl",
                    passport_name=None,
                    manager="Аня",
                    checklist=[],
                )
            }
        ),
    )
    await repo.set_topic_thread(case.id, 500, created_by=0)
    disp, board = _dispatcher(db_pool, _registry(doctor_id))

    await disp.ask_question(
        QuestionAsk(
            contact_id=contact_id,
            program="surrogate",
            text_ru="а по анализам что?",
            sender_name="Аня",
            sender_id=42,
            girl_name="Girl",
            manager="Аня",
            passport_file_id="p",
        )
    )

    board.open_question_surface.assert_not_awaited()
    board.ensure_topic.assert_not_awaited()  # the topic is live
    fresh = await repo.get(case.id)
    assert fresh is not None
    assert fresh.pending_question is True


async def _question_born_case(
    pool: asyncpg.Pool, doctor_id: int, contact_id: int, *, rounds: bool = False
) -> tuple[DoctorCaseRepository, int]:
    repo = DoctorCaseRepository(pool)
    case = await repo.get_or_create(
        contact_id=contact_id, doctor_id=doctor_id, group_db_id=1
    )
    update: dict[str, object] = {
        "header": CaseHeader(
            passport_file_id=None,
            program="surrogate",
            girl_name="Girl",
            passport_name=None,
            manager="Аня",
            checklist=[],
        ),
        "question_glyph": "❓",
        "question_card_mid": 11,
        "question_board_mid": 12,
    }
    if rounds:
        update["rounds"] = [CaseRound(no=1, kind=RoundKind.PRIMARY, send_id=10)]
    await repo.apply_to_snapshot(case.id, lambda s: s.model_copy(update=update))
    await repo.set_topic_thread(case.id, 500, created_by=0)
    await repo.set_pending_question(case.id, value=True)
    return repo, case.id


async def test_cancel_question_flips_the_question_stage_and_frees_the_sweep(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    # f9 §4.9: the reason travels as a plain named message (never pinned), the
    # glyph flips ❓→🚫, the hold is released.
    contact_id, doctor_id = await _seed(db_pool)
    repo, case_id = await _question_born_case(db_pool, doctor_id, contact_id)
    disp, board = _dispatcher(db_pool, _registry(doctor_id))

    await disp.cancel_question(
        contact_id=contact_id,
        reason_ru="передумали",
        sender_name="Аня",
        sender_id=42,
    )

    board.repaint_question_stage.assert_awaited_once()
    assert board.repaint_question_stage.await_args.kwargs["glyph"] == "🚫"
    fresh = await repo.get(case_id)
    assert fresh is not None
    assert fresh.pending_question is False


async def test_cancel_question_repaints_nothing_once_she_is_in_workup(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    contact_id, doctor_id = await _seed(db_pool)
    repo, case_id = await _question_born_case(
        db_pool, doctor_id, contact_id, rounds=True
    )
    disp, board = _dispatcher(db_pool, _registry(doctor_id))

    await disp.cancel_question(
        contact_id=contact_id,
        reason_ru="передумали",
        sender_name="Аня",
        sender_id=42,
    )

    board.repaint_question_stage.assert_not_awaited()
    fresh = await repo.get(case_id)
    assert fresh is not None
    assert fresh.pending_question is False


async def test_cancel_question_without_a_case_raises(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    contact_id, doctor_id = await _seed(db_pool)
    disp, _board = _dispatcher(db_pool, _registry(doctor_id))

    with pytest.raises(DoctorCaseNotFoundError):
        await disp.cancel_question(
            contact_id=contact_id,
            reason_ru="передумали",
            sender_name="Аня",
            sender_id=42,
        )
