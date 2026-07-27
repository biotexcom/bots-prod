"""DoctorBoardService — board/topic post seam, frozen file ordinals, self-heal.

Real DoctorCaseRepository over test PG; GroupSender/TopicService are AsyncMock.
The sender is spec-less so the T10-added `send_media_group` is callable here.
"""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace
from typing import Any, Literal, cast
from unittest.mock import AsyncMock, MagicMock, patch

import asyncpg
import pytest
import structlog
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound

from apps.doctor.config import DoctorGroupConfig, DoctorRegistry, DutyRow
from apps.doctor.models.case import DoctorCase
from apps.doctor.models.enums import (
    DoctorCaseEventType,
    DoctorDutyKind,
    DoctorGroupLabel,
    RoundKind,
)
from apps.doctor.models.snapshot import CaseHeader, CaseRound
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from apps.doctor.services.board_service import (
    DoctorBoardService,
    PostedFile,
    RecordedVerdict,
)
from apps.doctor.services.delivery import DeliveryItem
from libs.core.date_format import format_day_month
from libs.doctor_link import DoctorVerdictKind
from libs.flows.delivered_refs import DeliveredKind, DeliveredRefsRepo
from libs.lab_link import CollectedFile, CollectedSet, CollectedSlot

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

_GROUP = -100


def _msg(mid: int) -> SimpleNamespace:
    return SimpleNamespace(message_id=mid)


def _cfg() -> DoctorGroupConfig:
    return DoctorGroupConfig(
        group_db_id=1, tg_group_id=_GROUP, label=DoctorGroupLabel.DOCTOR_1
    )


def _registry(doctor_id: int) -> DoctorRegistry:
    return DoctorRegistry(
        groups=(_cfg(),),
        duties=(
            DutyRow(
                duty_id=1,
                doctor_id=doctor_id,
                doctor_telegram_id=555,
                doctor_full_name="Dr",
                duty=DoctorDutyKind.SURROGATE_VERDICT,
                group_db_id=1,
                tg_group_id=_GROUP,
                is_primary=True,
            ),
        ),
    )


def _sender() -> AsyncMock:
    s = AsyncMock()
    s.send_photo.return_value = _msg(101)
    s.send_document.return_value = _msg(102)
    s.send_video.return_value = _msg(103)
    s.send_message.return_value = _msg(104)
    s.send_media_group.side_effect = lambda chat_id, media, **kw: [
        _msg(200 + i) for i in range(len(media))
    ]
    return s


def _collected(send_id: int = 10) -> CollectedSet:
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
        files=(
            CollectedFile(
                file_id="f1", file_kind="document", size_bytes=None, gs_uri=None
            ),
        ),
    )
    return CollectedSet(
        send_id=send_id,
        program="surrogate",
        passport_file_id="passport-x",
        passport_name="IVANOVA",
        slots=(slot,),
    )


def _collected_three_kinds(send_id: int = 10) -> CollectedSet:
    """One slot of each checklist kind — analyses / УЗИ (+video) / анкета."""

    def _slot(
        slot_id: str,
        label: str,
        kind: Literal["analysis", "ultrasound"],
        *,
        is_document: bool = False,
    ) -> CollectedSlot:
        return CollectedSlot(
            slot_id=slot_id,
            label_ru=label,
            kind=kind,
            is_document=is_document,
            form_date=None,
            conclusion=None,
            recommendation=None,
            has_finding=False,
            parameters=(),
            files=(
                CollectedFile(
                    file_id=f"{slot_id}-1",
                    file_kind="document",
                    size_bytes=None,
                    gs_uri=None,
                ),
            ),
        )

    return CollectedSet(
        send_id=send_id,
        program="surrogate",
        passport_file_id="passport-x",
        passport_name="IVANOVA",
        slots=(
            _slot("cbc_esr", "Кровь", "analysis"),
            _slot("us_pelvis", "УЗИ малого таза", "ultrasound"),
            _slot("uzi_video", "Видео УЗИ", "ultrasound"),
            _slot("anketa", "Анкета", "analysis", is_document=True),
        ),
    )


def _posted(file_ids: list[str]) -> list[PostedFile]:
    return [
        PostedFile(file_id=f, kind="document", caption="", message_id=i)
        for i, f in enumerate(file_ids, start=1)
    ]


async def _seed(
    pool: asyncpg.Pool,
) -> tuple[DoctorCaseRepository, DoctorCase, int]:
    contact_id = await pool.fetchval(
        "INSERT INTO call_bot.contacts (name) VALUES ('Girl') RETURNING id"
    )
    doctor_id = await pool.fetchval(
        "INSERT INTO call_bot.doctor_partners (full_name, medical_role, telegram_id) "
        "VALUES ('Dr', 'gynecologist', 555) RETURNING id"
    )
    repo = DoctorCaseRepository(pool)
    case = await repo.get_or_create(
        contact_id=contact_id, doctor_id=doctor_id, group_db_id=None
    )
    return repo, case, doctor_id


async def _service(
    pool: asyncpg.Pool,
    doctor_id: int,
    sender: AsyncMock,
    delivered: AsyncMock | None = None,
) -> DoctorBoardService:
    topics = AsyncMock()
    topics.ensure_personal_topic.return_value = 500
    return DoctorBoardService(
        case_repo=DoctorCaseRepository(pool),
        topics=topics,
        sender=sender,
        registry=_registry(doctor_id),
        delivered=delivered or AsyncMock(spec=DeliveredRefsRepo),
    )


async def test_record_round_writes_delivered_file_refs(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    # f8b row 16 writer 1: every dispatched round file lands one FILE ref in
    # the deliveries map, keyed by its posted message id.
    _repo, case, doctor_id = await _seed(db_pool)
    delivered = AsyncMock(spec=DeliveredRefsRepo)
    svc = await _service(db_pool, doctor_id, _sender(), delivered=delivered)
    await svc.record_round(
        case.id,
        send_id=10,
        round_no=1,
        board_mid=1,
        topic_mid=2,
        posted=_posted(["a", "b"]),
    )
    assert delivered.record.await_count == 2
    kw = delivered.record.await_args_list[0].kwargs
    assert kw["kind"] is DeliveredKind.FILE
    assert kw["message_id"] == 1  # the posted file's message id
    ref = kw["ref"]
    assert ref["file_no"] == 1
    assert ref["case_id"] == case.id
    assert ref["album_key"] == f"case{case.id}r1"
    assert ref["label"] == "document"  # caption empty -> kind fallback


async def test_record_round_freezes_ordinals_across_rounds(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    repo, case, doctor_id = await _seed(db_pool)
    svc = await _service(db_pool, doctor_id, _sender())

    await svc.record_round(
        case.id,
        send_id=10,
        round_no=1,
        board_mid=1,
        topic_mid=2,
        posted=_posted(["a", "b", "c"]),
    )
    await svc.record_round(
        case.id,
        send_id=11,
        round_no=2,
        board_mid=4,
        topic_mid=5,
        posted=_posted(["d", "e"]),
    )

    snap = await repo.read_snapshot(case.id)
    assert [r.file_no for r in snap.rounds[0].file_refs] == [1, 2, 3]
    assert [r.file_no for r in snap.rounds[1].file_refs] == [4, 5]  # never re-sorted


async def test_open_case_surface_is_idempotent_for_send_id(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    repo, case, doctor_id = await _seed(db_pool)
    sender = _sender()
    svc = await _service(db_pool, doctor_id, sender)

    surface = await svc.open_case_surface(
        case=case,
        cfg=_cfg(),
        cs=_collected(),
        girl_name="Girl",
        manager="Alisa",
    )
    await svc.record_round(
        case.id,
        send_id=10,
        round_no=1,
        board_mid=surface.board_mid,
        topic_mid=surface.topic_card_mid,
        posted=[],
    )
    posts_after_first = sender.send_photo.call_count

    case2 = await repo.get(case.id)
    assert case2 is not None
    again = await svc.open_case_surface(
        case=case2,
        cfg=_cfg(),
        cs=_collected(),
        girl_name="Girl",
        manager="Alisa",
    )
    assert again == surface  # the same three ids, not a re-post
    assert sender.send_photo.call_count == posts_after_first  # no re-post


async def test_post_to_topic_zero_items_sends_message(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    _, case, doctor_id = await _seed(db_pool)
    sender = _sender()
    svc = await _service(db_pool, doctor_id, sender)
    posted = await svc.post_to_topic(
        cfg=_cfg(), case_id=case.id, thread_id=500, items=(), caption="hi"
    )
    assert posted == []
    sender.send_message.assert_awaited_once()


async def test_post_to_topic_one_item_sends_single_document(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    _, case, doctor_id = await _seed(db_pool)
    sender = _sender()
    svc = await _service(db_pool, doctor_id, sender)
    items = (DeliveryItem(file_id="d1", kind="document", size_bytes=None, gs_uri=None),)
    posted = await svc.post_to_topic(
        cfg=_cfg(), case_id=case.id, thread_id=500, items=items, caption="cap"
    )
    assert len(posted) == 1 and posted[0].file_id == "d1"
    sender.send_document.assert_awaited_once()
    sender.send_media_group.assert_not_called()


async def test_post_to_topic_two_documents_use_media_group(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    _, case, doctor_id = await _seed(db_pool)
    sender = _sender()
    svc = await _service(db_pool, doctor_id, sender)
    items = tuple(
        DeliveryItem(file_id=f"d{i}", kind="document", size_bytes=None, gs_uri=None)
        for i in range(2)
    )
    posted = await svc.post_to_topic(
        cfg=_cfg(), case_id=case.id, thread_id=500, items=items, caption="cap"
    )
    assert len(posted) == 2
    sender.send_media_group.assert_awaited_once()


async def test_post_to_topic_eleven_items_chunk_into_group_plus_single(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    _, case, doctor_id = await _seed(db_pool)
    sender = _sender()
    svc = await _service(db_pool, doctor_id, sender)
    items = tuple(
        DeliveryItem(file_id=f"d{i}", kind="document", size_bytes=None, gs_uri=None)
        for i in range(11)
    )
    posted = await svc.post_to_topic(
        cfg=_cfg(), case_id=case.id, thread_id=500, items=items, caption="cap"
    )
    assert len(posted) == 11
    assert sender.send_media_group.await_count == 1  # the 10-item chunk
    assert sender.send_document.await_count == 1  # the trailing single


async def test_the_summary_rides_the_last_album_not_the_first(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    """F2-55-доп-2: «Пачка №3 (последняя) — альбом, СВОДКА снизу». Packs 1..n-1
    go WITHOUT text; the summary hangs under the final batch, where the doctor
    reads it after seeing every file."""
    _repo, case, doctor_id = await _seed(db_pool)
    sender = _sender()
    svc = await _service(db_pool, doctor_id, sender)
    items = tuple(
        DeliveryItem(file_id=f"f{i}", kind="document", size_bytes=None, gs_uri=None)
        for i in range(12)  # 10 + 2 → two albums
    )

    await svc.post_to_topic(
        cfg=_cfg(), case_id=case.id, thread_id=2, items=items, caption="СВОДКА"
    )

    first_album, second_album = sender.send_media_group.await_args_list
    assert all(m.caption is None for m in first_album.args[1])
    assert second_album.args[1][-1].caption == "СВОДКА"


async def test_an_over_budget_caption_becomes_a_follow_up_message(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    """A medical summary is NEVER truncated (clarify #12): over the 1024-char
    media cap the album ships bare and the whole text follows as its own
    message. Telegram rejects an over-cap caption outright — and so does the
    mock server's validator, which is what would have caught this in E2E."""
    _repo, case, doctor_id = await _seed(db_pool)
    sender = _sender()
    svc = await _service(db_pool, doctor_id, sender)
    long_caption = "и" * 1100
    items = tuple(
        DeliveryItem(file_id=f"f{i}", kind="document", size_bytes=None, gs_uri=None)
        for i in range(2)
    )

    with structlog.testing.capture_logs() as logs:
        await svc.post_to_topic(
            cfg=_cfg(),
            case_id=case.id,
            thread_id=2,
            items=items,
            caption=long_caption,
        )

    album = sender.send_media_group.await_args.args[1]
    assert all(m.caption is None for m in album)
    assert sender.send_message.await_args.kwargs["text"] == long_caption
    assert any(e["event"] == "doctor_delivery_caption_overflow" for e in logs)


async def test_an_over_budget_caption_on_a_lone_file_also_follows(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    _repo, case, doctor_id = await _seed(db_pool)
    sender = _sender()
    svc = await _service(db_pool, doctor_id, sender)
    long_caption = "и" * 1100

    await svc.post_to_topic(
        cfg=_cfg(),
        case_id=case.id,
        thread_id=2,
        items=(
            DeliveryItem(file_id="f1", kind="document", size_bytes=None, gs_uri=None),
        ),
        caption=long_caption,
    )

    assert sender.send_document.await_args.kwargs["caption"] is None
    assert sender.send_message.await_args.kwargs["text"] == long_caption


async def test_post_to_topic_thread_gone_self_heals_once(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    _repo, case, doctor_id = await _seed(db_pool)
    sender = _sender()
    svc = await _service(db_pool, doctor_id, sender)
    # Give the case a header + a bound (stale) thread so the rebuild path works.
    await svc.open_case_surface(
        case=case,
        cfg=_cfg(),
        cs=_collected(),
        girl_name="Girl",
        manager="A",
    )
    gone = TelegramBadRequest(
        method=MagicMock(), message="Bad Request: message thread not found"
    )
    sender.send_document.side_effect = [gone, _msg(777)]
    items = (DeliveryItem(file_id="d1", kind="document", size_bytes=None, gs_uri=None),)

    posted = await svc.post_to_topic(
        cfg=_cfg(), case_id=case.id, thread_id=999, items=items, caption="cap"
    )
    assert len(posted) == 1 and posted[0].message_id == 777
    sender.forget = None
    # a second thread-gone must propagate
    sender.send_document.side_effect = [gone, gone]
    with pytest.raises(TelegramBadRequest):
        await svc.post_to_topic(
            cfg=_cfg(), case_id=case.id, thread_id=999, items=items, caption="cap"
        )


async def test_toggle_list_show_includes_checklist(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    _, case, doctor_id = await _seed(db_pool)
    svc = await _service(db_pool, doctor_id, _sender())
    await svc.open_case_surface(
        case=case,
        cfg=_cfg(),
        cs=_collected(),
        girl_name="Girl",
        manager="A",
    )
    caption, _kb = await svc.toggle_list(case.id, show=True, cs=_collected())
    assert "✅ Кровь" in caption
    caption_hidden, _ = await svc.toggle_list(case.id, show=False, cs=_collected())
    assert "✅ Кровь" not in caption_hidden


async def test_board_caption_uses_frozen_business_today(
    db_pool: asyncpg.Pool,
    cleanup_doctor: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The board/topic caption date is the dispatch day (business_today, Tashkent).
    frozen = date(2026, 7, 10)
    monkeypatch.setattr(
        "apps.doctor.services.board_service.business_today", lambda: frozen
    )
    _, case, doctor_id = await _seed(db_pool)
    sender = _sender()
    svc = await _service(db_pool, doctor_id, sender)
    await svc.open_case_surface(
        case=case,
        cfg=_cfg(),
        cs=_collected(),
        girl_name="Girl",
        manager="A",
    )
    # the General-thread board card (message_thread_id == GENERAL_THREAD_ID == 1)
    board_call = next(
        c
        for c in sender.send_photo.await_args_list
        if c.kwargs["message_thread_id"] == 1
    )
    assert format_day_month(frozen) in board_call.kwargs["caption"]


async def test_a_lost_topic_copy_is_paged_and_recreated(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    """F2-62, the live 12:04 fact: the board twin wore «🟢 Подходит» and the
    pinned topic twin stayed on the old caption, because the repaint could not
    find it and moved on silently."""
    repo, case, doctor_id = await _seed(db_pool)
    sender = _sender()
    svc = await _service(db_pool, doctor_id, sender)
    surface = await svc.open_case_surface(
        case=case, cfg=_cfg(), cs=_collected(), girl_name="Girl", manager="A"
    )
    await svc.record_round(
        case.id,
        send_id=10,
        round_no=1,
        board_mid=surface.board_mid,
        topic_mid=surface.topic_card_mid,
        posted=[],
    )
    # the topic copy is gone; the board copy still edits fine
    sender.edit_message_caption.side_effect = [
        TelegramNotFound(method=MagicMock(), message="message to edit not found"),
        None,
    ]
    sender.send_photo.reset_mock()

    with structlog.testing.capture_logs() as logs:
        await svc.commit_verdict_surface(
            case_id=case.id,
            thread_id=surface.thread_id,
            verdict=RecordedVerdict(
                text="Подходит.",
                kind=DoctorVerdictKind.APPROVED,
                has_treatment=False,
                has_analyses=False,
            ),
            actor_id=1,
        )

    assert any(e["event"] == "doctor_card_copy_lost" for e in logs)
    sender.send_photo.assert_awaited_once()  # the topic copy re-posted
    sender.pin_chat_message.assert_awaited()  # …and re-pinned
    snap = await repo.read_snapshot(case.id)
    assert snap.rounds[-1].topic_card_message_id == 101  # the FRESH id, rebound
    assert snap.rounds[-1].board_card_message_id == surface.board_mid  # untouched


async def test_a_failed_recreate_never_takes_the_verdict_event_down(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    """fix-4 post-work (silent-failure review): `_recreate_copy` ends with a DB
    rebind, and asyncpg errors are NOT in the Telegram-only `_DEGRADE_ERRORS`.
    Unguarded, a rebind failure blew through `commit_verdict_surface`: the
    VERDICT_COMMITTED event was never written (`has_verdict_committed` False
    forever → every rebuild re-posts the verdict), and the SIBLING recreate was
    skipped. Each recreate now degrades on its own."""
    repo, case, doctor_id = await _seed(db_pool)
    sender = _sender()
    svc = await _service(db_pool, doctor_id, sender)
    surface = await svc.open_case_surface(
        case=case, cfg=_cfg(), cs=_collected(), girl_name="Girl", manager="A"
    )
    await svc.record_round(
        case.id,
        send_id=10,
        round_no=1,
        board_mid=surface.board_mid,
        topic_mid=surface.topic_card_mid,
        posted=[],
    )
    # BOTH twins are lost; the FIRST rebind blows up with a DB error.
    sender.edit_message_caption.side_effect = [
        TelegramNotFound(method=MagicMock(), message="message to edit not found"),
        TelegramNotFound(method=MagicMock(), message="message to edit not found"),
    ]
    real_apply = DoctorCaseRepository.apply_to_snapshot
    rebind_calls = 0

    async def _flaky(self: DoctorCaseRepository, case_id: int, fn: Any) -> Any:
        nonlocal rebind_calls
        rebind_calls += 1
        if rebind_calls == 1:  # the topic copy's rebind
            raise asyncpg.PostgresError("connection blip")
        return await real_apply(self, case_id, fn)

    with (
        structlog.testing.capture_logs() as logs,
        patch.object(DoctorCaseRepository, "apply_to_snapshot", _flaky),
    ):
        await svc.commit_verdict_surface(  # must NOT raise
            case_id=case.id,
            thread_id=surface.thread_id,
            verdict=RecordedVerdict(
                text="Подходит.",
                kind=DoctorVerdictKind.APPROVED,
                has_treatment=False,
                has_analyses=False,
            ),
            actor_id=1,
        )

    failed = [e for e in logs if e["event"] == "doctor_card_copy_recreate_failed"]
    assert [e["copy"] for e in failed] == ["topic"]  # paged, not swallowed
    recreated = [e for e in logs if e["event"] == "doctor_card_copy_recreated"]
    assert [e["copy"] for e in recreated] == ["board"]  # the sibling still ran
    # …and rebound the CORRECT field: the board id moved to the fresh post,
    # the topic id stayed on the old (dead) one whose rebind failed.
    snap = await repo.read_snapshot(case.id)
    assert snap.rounds[-1].board_card_message_id == recreated[0]["message_id"]
    assert snap.rounds[-1].topic_card_message_id == surface.topic_card_mid
    # the whole point: the VERDICT_COMMITTED event still landed
    assert await repo.has_verdict_committed(case.id, 1) is True


async def test_toggle_list_keeps_the_verdict_status_on_a_decided_card(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    """F2-60 §6, the live 20:08 bug: after a verdict the card carried
    «🟢 Подходит», and a 📋 press redrew it WITHOUT the verdict line."""
    repo, case, doctor_id = await _seed(db_pool)
    svc = await _service(db_pool, doctor_id, _sender())
    surface = await svc.open_case_surface(
        case=case, cfg=_cfg(), cs=_collected(), girl_name="Girl", manager="A"
    )
    await svc.record_round(
        case.id,
        send_id=10,
        round_no=1,
        board_mid=surface.board_mid,
        topic_mid=surface.topic_card_mid,
        posted=[],
    )
    await repo.insert_event(
        case.id,
        DoctorCaseEventType.VERDICT_COMMITTED,
        {
            "round_no": 1,
            "kind": "approved",
            "text": "ok",
            "tail": "· 🟢 Подходит",
            "glyphs": "🟢",
            "has_treatment": False,
            "has_analyses": False,
        },
        0,
    )

    shown, _kb = await svc.toggle_list(case.id, show=True, cs=None)
    hidden, _kb2 = await svc.toggle_list(case.id, show=False, cs=None)

    assert "🟢 Подходит" in shown
    assert "🟢 Подходит" in hidden


async def test_toggle_list_shows_waiting_before_any_verdict(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    _repo, case, doctor_id = await _seed(db_pool)
    svc = await _service(db_pool, doctor_id, _sender())
    await svc.open_case_surface(
        case=case, cfg=_cfg(), cs=_collected(), girl_name="Girl", manager="A"
    )
    caption, _kb = await svc.toggle_list(case.id, show=False, cs=None)
    assert "🔵 Ждёт заключения" in caption


async def test_toggle_list_renders_the_three_checklist_blocks(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    """F2-60 §3 — and the reason the kinds are persisted: the production 📋
    handler passes `cs=None`, so the blocks must survive on the header alone."""
    _repo, case, doctor_id = await _seed(db_pool)
    svc = await _service(db_pool, doctor_id, _sender())
    await svc.open_case_surface(
        case=case,
        cfg=_cfg(),
        cs=_collected_three_kinds(),
        girl_name="Girl",
        manager="A",
    )
    caption, _kb = await svc.toggle_list(case.id, show=True, cs=None)
    body = caption.split("\n\n")
    assert body[2] == "✅ Кровь"
    assert body[3] == "✅ УЗИ малого таза\n✅ Видео УЗИ"
    assert body[4] == "✅ Анкета"


def test_a_pre_fix4_header_still_shows_its_flat_checklist() -> None:
    """fix-4 post-work (mutation-proven gap): every case dispatched BEFORE
    fix-4 carries `checklist` labels but NO `checklist_entries` — deleting the
    legacy branch left the whole suite green, yet the first 📋 press on any
    such card would render an EMPTY checklist. Pin the flat-list fallback."""
    header = CaseHeader(
        passport_file_id=None,
        program="surrogate",
        girl_name="Girl",
        passport_name=None,
        manager=None,
        checklist=["Кровь", "УЗИ малого таза"],
        checklist_entries=[],
    )
    blocks = DoctorBoardService._checklist_blocks_for(header, None)
    assert blocks == ("✅ Кровь\n✅ УЗИ малого таза",)


async def test_record_round_stamps_the_dispatch_date(
    db_pool: asyncpg.Pool,
    cleanup_doctor: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # F2-11: the dispatch day is FROZEN on the round at record time.
    monkeypatch.setattr(
        "apps.doctor.services.board_service.business_today",
        lambda: date(2026, 7, 10),
    )
    repo, case, doctor_id = await _seed(db_pool)
    svc = await _service(db_pool, doctor_id, _sender())
    await svc.record_round(
        case.id, send_id=10, round_no=1, board_mid=1, topic_mid=2, posted=[]
    )
    snap = await repo.read_snapshot(case.id)
    assert snap.rounds[-1].dispatch_date == date(2026, 7, 10)


async def test_rebuild_shows_the_stored_date_not_the_sweep_day(
    db_pool: asyncpg.Pool,
    cleanup_doctor: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """F2-11 live bug: every caption site called `business_today()` fresh, so a
    topic rebuilt after a sweep re-dated the card to the SWEEP day."""
    monkeypatch.setattr(
        "apps.doctor.services.board_service.business_today",
        lambda: date(2026, 7, 10),
    )
    _repo, case, doctor_id = await _seed(db_pool)
    sender = _sender()
    svc = await _service(db_pool, doctor_id, sender)
    surface = await svc.open_case_surface(
        case=case, cfg=_cfg(), cs=_collected(), girl_name="Камила", manager=None
    )
    await svc.record_round(
        case.id,
        send_id=10,
        round_no=1,
        board_mid=surface.board_mid,
        topic_mid=surface.topic_card_mid,
        posted=[],
    )
    # …the sweep deletes the thread; the doctor re-opens it eleven days later.
    monkeypatch.setattr(
        "apps.doctor.services.board_service.business_today",
        lambda: date(2026, 7, 21),
    )
    cast(AsyncMock, svc._topics).ensure_personal_topic.return_value = 999
    sender.reset_mock()

    await svc.ensure_topic(case.id, operator_id=1)

    caption = sender.send_photo.await_args.kwargs["caption"]
    assert format_day_month(date(2026, 7, 10)) in caption
    assert format_day_month(date(2026, 7, 21)) not in caption


async def test_question_card_keeps_the_ask_date_across_a_repaint(
    db_pool: asyncpg.Pool,
    cleanup_doctor: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """F2-11, the question half: the card shows the day she ASKED, not the day
    the doctor happened to answer."""
    monkeypatch.setattr(
        "apps.doctor.services.board_service.business_today",
        lambda: date(2026, 7, 9),
    )
    repo, case, doctor_id = await _seed(db_pool)
    sender = _sender()
    svc = await _service(db_pool, doctor_id, sender)
    await svc.open_question_surface(
        case=case,
        cfg=_cfg(),
        program="surrogate",
        girl_name="Girl",
        manager=None,
        passport_file_id="passport-x",
    )
    assert (await repo.read_snapshot(case.id)).question_ask_date == date(2026, 7, 9)

    monkeypatch.setattr(
        "apps.doctor.services.board_service.business_today",
        lambda: date(2026, 7, 14),
    )
    await svc.repaint_question_stage(case.id, glyph="🟢")

    caption = sender.edit_message_caption.await_args.args[2]
    assert format_day_month(date(2026, 7, 9)) in caption
    assert format_day_month(date(2026, 7, 14)) not in caption


async def test_refresh_board_keyboard_edits_latest_board_card(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    _, case, doctor_id = await _seed(db_pool)
    sender = _sender()
    svc = await _service(db_pool, doctor_id, sender)
    surface = await svc.open_case_surface(
        case=case,
        cfg=_cfg(),
        cs=_collected(),
        girl_name="Girl",
        manager="A",
    )
    await svc.record_round(
        case.id,
        send_id=10,
        round_no=1,
        board_mid=surface.board_mid,
        topic_mid=surface.topic_card_mid,
        posted=[],
    )
    await svc.refresh_board_keyboard(case.id)
    sender.edit_message_reply_markup.assert_awaited()


async def test_secondary_round_replies_to_prev_and_carries_the_verdict_status(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    """ф6 T9: a secondary round's cards reply to round 1's cards and carry the
    previous verdict — since fix-4 (F2-60) as the card's STATUS line, composed
    from the stored `kind`, not as the free-text tail the event also records."""
    repo, case, doctor_id = await _seed(db_pool)
    sender = _sender()
    svc = await _service(db_pool, doctor_id, sender)
    await svc.record_round(
        case.id, send_id=10, round_no=1, board_mid=1, topic_mid=2, posted=[]
    )
    await repo.insert_event(
        case.id,
        DoctorCaseEventType.VERDICT_COMMITTED,
        {
            "round_no": 1,
            "kind": "approved",
            "text": "ok",
            "tail": "🟢 подходит",
            "glyphs": "",
        },
        0,
    )
    case2 = await repo.get(case.id)
    assert case2 is not None
    await svc.open_case_surface(
        case=case2,
        cfg=_cfg(),
        cs=_collected(send_id=11),
        girl_name="Камила",
        manager=None,
        round_kind="secondary",
    )
    calls = sender.send_photo.call_args_list
    reply_ids = {
        c.kwargs["reply_parameters"].message_id
        for c in calls
        if c.kwargs.get("reply_parameters") is not None
    }
    assert reply_ids == {1, 2}  # board card → 1, topic anchor → 2
    assert all("🟢 Подходит" in (c.kwargs.get("caption") or "") for c in calls)


async def test_record_round_persists_secondary_kind(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    repo, case, doctor_id = await _seed(db_pool)
    svc = await _service(db_pool, doctor_id, _sender())
    await svc.record_round(
        case.id,
        send_id=11,
        round_no=1,
        board_mid=1,
        topic_mid=2,
        posted=[],
        kind=RoundKind.SECONDARY,
    )
    snap = await repo.read_snapshot(case.id)
    assert snap.rounds[0].kind == RoundKind.SECONDARY


async def test_rebuild_reposts_all_rounds_verdicts_never_pinned(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    """ф6 T10 + fix-4 F2-59 §1: a swept 2-round decided case rebuilds the FULL
    history — both round cards (reply-chained), their files, both verdicts —
    and only the ANCHORS are pinned; a rebuilt verdict is an ordinary message."""
    repo, case, doctor_id = await _seed(db_pool)
    sender = _sender()
    delivered = AsyncMock(spec=DeliveredRefsRepo)
    svc = await _service(db_pool, doctor_id, sender, delivered=delivered)
    topics = cast(AsyncMock, svc._topics)

    surface = await svc.open_case_surface(
        case=case, cfg=_cfg(), cs=_collected(10), girl_name="Камила", manager=None
    )
    await svc.record_round(
        case.id,
        send_id=10,
        round_no=1,
        board_mid=surface.board_mid,
        topic_mid=surface.topic_card_mid,
        posted=_posted(["a"]),
    )
    case2 = await repo.get(case.id)
    assert case2 is not None
    surface2 = await svc.open_case_surface(
        case=case2,
        cfg=_cfg(),
        cs=_collected(11),
        girl_name="Камила",
        manager=None,
        round_kind="secondary",
    )
    await svc.record_round(
        case.id,
        send_id=11,
        round_no=2,
        board_mid=surface2.board_mid,
        topic_mid=surface2.topic_card_mid,
        posted=_posted(["b"]),
        kind=RoundKind.SECONDARY,
    )
    for rn in (1, 2):
        await repo.insert_event(
            case.id,
            DoctorCaseEventType.VERDICT_COMMITTED,
            {
                "round_no": rn,
                "kind": "approved",
                "text": f"verdict {rn}",
                "tail": f"🟢 r{rn}",
                "glyphs": "",
            },
            0,
        )

    # a swept topic → ensure_personal_topic returns a NEW thread id → rebuild arm
    topics.ensure_personal_topic.return_value = 999
    sender.reset_mock()
    delivered.reset_mock()
    await svc.ensure_topic(case.id, operator_id=1)

    assert sender.send_photo.call_count == 2  # both round cards re-posted
    # f8b row 16 writer 2 (post-work coverage): every RE-POSTED round file
    # re-lands its FILE ref in the deliveries map on the rebuilt topic.
    assert delivered.record.await_count == 2
    rebuilt_kinds = {c.kwargs["kind"] for c in delivered.record.await_args_list}
    assert rebuilt_kinds == {DeliveredKind.FILE}
    texts = [c.kwargs.get("text") for c in sender.send_message.call_args_list]
    assert "verdict 1" in texts
    assert "verdict 2" in texts
    # fix-4 post-work (mutation-proven gap): `>= 2` was satisfied by anchor pins
    # alone, so a reintroduced verdict pin in `_repost_round_verdict` passed
    # every test. EXACTLY the two anchors are pinned — verdicts never (F2-59 §1).
    assert sender.pin_chat_message.call_count == 2


async def test_open_question_surface_births_the_photo_card_and_one_board_card(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    # f9 §4.3 scene 1: ❓ title, a PINNED first-stage card with NO buttons, and
    # EXACTLY ONE board card carrying only the 📂 jump button.
    repo, case, doctor_id = await _seed(db_pool)
    sender = _sender()
    svc = await _service(db_pool, doctor_id, sender)

    thread_id = await svc.open_question_surface(
        case=case,
        cfg=_cfg(),
        program="surrogate",
        girl_name="Girl",
        manager="A",
        passport_file_id="passport-x",
    )

    assert thread_id == 500
    topics = cast("AsyncMock", svc._topics)
    title = topics.ensure_personal_topic.await_args.kwargs["name"]
    assert title.startswith("❓")
    # Two photo cards: the pinned first-stage one and the board one.
    assert sender.send_photo.await_count == 2
    first_stage = sender.send_photo.await_args_list[0]
    assert first_stage.kwargs.get("reply_markup") is None or not (
        first_stage.kwargs["reply_markup"].inline_keyboard
    )
    board_kb = sender.send_photo.await_args_list[1].kwargs["reply_markup"]
    assert len(board_kb.inline_keyboard) == 1
    assert len(board_kb.inline_keyboard[0]) == 1
    sender.pin_chat_message.assert_awaited_once()

    snap = await repo.read_snapshot(case.id)
    assert snap.question_glyph == "❓"
    assert snap.question_card_mid is not None
    assert snap.question_board_mid is not None
    assert snap.question_card_mid in snap.pinned_message_ids
    assert snap.header is not None
    assert snap.header.passport_file_id == "passport-x"


async def test_open_question_surface_falls_back_to_a_text_card(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    # f9 §0 clarification 4: photo when one exists, text card otherwise.
    repo, case, doctor_id = await _seed(db_pool)
    sender = _sender()
    svc = await _service(db_pool, doctor_id, sender)

    await svc.open_question_surface(
        case=case,
        cfg=_cfg(),
        program="surrogate",
        girl_name="Girl",
        manager=None,
        passport_file_id=None,
    )

    sender.send_photo.assert_not_awaited()
    assert sender.send_message.await_count == 2  # first-stage + board card
    snap = await repo.read_snapshot(case.id)
    assert snap.header is not None
    assert snap.header.passport_file_id is None


async def test_rebuild_reposts_the_first_stage_card_for_a_round_less_case(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    # f9 §4.4: a swept question topic must never come back bodyless — the
    # rebuild re-posts + re-pins the first-stage card under its true glyph.
    repo, case, doctor_id = await _seed(db_pool)
    sender = _sender()
    svc = await _service(db_pool, doctor_id, sender)
    header = CaseHeader(
        passport_file_id="passport-x",
        program="surrogate",
        girl_name="Girl",
        passport_name=None,
        manager="Аня",
        checklist=[],
    )
    await repo.apply_to_snapshot(
        case.id,
        lambda s: s.model_copy(
            update={"header": header, "question_glyph": "🟢", "question_card_mid": 1},
        ),
    )
    await repo.set_topic_thread(case.id, 400, created_by=0)

    await svc.ensure_topic(case.id, operator_id=0)

    topics = cast("AsyncMock", svc._topics)
    assert topics.ensure_personal_topic.await_args.kwargs["name"].startswith("🟢")
    sender.send_photo.assert_awaited_once()  # exactly ONE first-stage card
    assert sender.send_photo.await_args.kwargs["caption"].startswith("🟢")
    sender.pin_chat_message.assert_awaited_once()
    snap = await repo.read_snapshot(case.id)
    assert snap.question_card_mid == 101  # the freshly posted photo message


async def test_open_case_surface_upgrades_a_question_born_header_and_retitles(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    # f9 §4.4 / grill §5.6: she was born from a question (passport-less header,
    # ❓ title). Real dispatch must replace the header with the CollectedSet one,
    # clear the question glyph and re-title the topic to the workup glyph.
    repo, case, doctor_id = await _seed(db_pool)
    sender = _sender()
    svc = await _service(db_pool, doctor_id, sender)
    await repo.apply_to_snapshot(
        case.id,
        lambda s: s.model_copy(
            update={
                "header": CaseHeader(
                    passport_file_id=None,
                    program="surrogate",
                    girl_name="Girl",
                    passport_name=None,
                    manager="Аня",
                    checklist=[],
                ),
                "question_glyph": "❓",
            }
        ),
    )

    await svc.open_case_surface(
        case=case, cfg=_cfg(), cs=_collected(), girl_name="Girl", manager="Аня"
    )

    snap = await repo.read_snapshot(case.id)
    assert snap.header is not None
    assert snap.header.passport_file_id == "passport-x"
    assert snap.header.passport_name == "IVANOVA"
    assert snap.question_glyph is None
    sender.edit_forum_topic.assert_awaited_once()
    assert sender.edit_forum_topic.await_args.kwargs["name"].startswith("🔵")


async def _question_stage_case(
    db_pool: asyncpg.Pool, sender: AsyncMock
) -> tuple[DoctorCaseRepository, DoctorCase, DoctorBoardService]:
    repo, case, doctor_id = await _seed(db_pool)
    svc = await _service(db_pool, doctor_id, sender)
    await repo.apply_to_snapshot(
        case.id,
        lambda s: s.model_copy(
            update={
                "header": CaseHeader(
                    passport_file_id="passport-x",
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
        ),
    )
    await repo.set_topic_thread(case.id, 500, created_by=0)
    await repo.set_pending_question(case.id, value=True)
    return repo, case, svc


async def test_ruling_cascade_paints_an_allow_green_and_releases_the_sweep(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    sender = _sender()
    repo, case, svc = await _question_stage_case(db_pool, sender)

    await svc.commit_question_ruling_surface(case_id=case.id, allow=True)

    captions = [c.args[2] for c in sender.edit_message_caption.await_args_list]
    assert len(captions) == 2  # topic card + board card
    assert all(c.startswith("🟢") for c in captions)
    assert sender.edit_forum_topic.await_args.kwargs["name"].startswith("🟢")
    snap = await repo.read_snapshot(case.id)
    assert snap.question_glyph == "🟢"
    fresh = await repo.get(case.id)
    assert fresh is not None
    assert fresh.pending_question is False


async def test_ruling_cascade_paints_a_deny_red(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    sender = _sender()
    repo, case, svc = await _question_stage_case(db_pool, sender)

    await svc.commit_question_ruling_surface(case_id=case.id, allow=False)

    captions = [c.args[2] for c in sender.edit_message_caption.await_args_list]
    assert all(c.startswith("🔴") for c in captions)
    assert (await repo.read_snapshot(case.id)).question_glyph == "🔴"


async def test_ruling_cascade_leaves_a_workup_topic_alone(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    # Scene 2 (she already has rounds): the title shows her workup stage.
    sender = _sender()
    repo, case, svc = await _question_stage_case(db_pool, sender)
    await repo.apply_to_snapshot(
        case.id,
        lambda s: s.model_copy(
            update={"rounds": [CaseRound(no=1, kind=RoundKind.PRIMARY, send_id=10)]}
        ),
    )

    await svc.commit_question_ruling_surface(case_id=case.id, allow=True)

    sender.edit_message_caption.assert_not_awaited()
    sender.edit_forum_topic.assert_not_awaited()
    fresh = await repo.get(case.id)
    assert fresh is not None
    assert fresh.pending_question is False  # the hold is released either way


async def test_a_failed_repaint_degrades_but_still_releases_the_sweep(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    # The event is already the record — a stale card must never undo it.
    sender = _sender()
    sender.edit_message_caption.side_effect = TelegramBadRequest(
        method=MagicMock(), message="message to edit not found"
    )
    repo, case, svc = await _question_stage_case(db_pool, sender)

    await svc.commit_question_ruling_surface(case_id=case.id, allow=False)

    fresh = await repo.get(case.id)
    assert fresh is not None
    assert fresh.pending_question is False


async def test_a_failed_sweep_release_propagates_and_never_degrades(
    db_pool: asyncpg.Pool, cleanup_doctor: None
) -> None:
    """The docstring's other half (f9 post-work pin): repaints DEGRADE, but the
    `pending_question` clear PROPAGATES — a refactor that widens the degrade
    catch over the clear would silently hold the sweep forever."""
    sender = _sender()
    _repo, case, _svc = await _question_stage_case(db_pool, sender)
    with (
        patch.object(
            DoctorCaseRepository,
            "set_pending_question",
            AsyncMock(side_effect=asyncpg.PostgresError("db hiccup")),
        ),
        pytest.raises(asyncpg.PostgresError),
    ):
        fresh_svc = await _service(db_pool, case.doctor_id, sender)
        await fresh_svc.commit_question_ruling_surface(case_id=case.id, allow=True)


def test_caption_budget_boundary_is_exact() -> None:
    """fix-4 post-work (mutation-proven gap): `<=` → `<` in `_caption_fits`
    survived — nothing pinned the exact 974-unit budget (1024 − 50 headroom)."""
    from apps.doctor.services.board_service import _CAPTION_BUDGET, _caption_fits

    assert _caption_fits("и" * _CAPTION_BUDGET) is True
    assert _caption_fits("и" * (_CAPTION_BUDGET + 1)) is False


def test_an_unknown_stored_kind_renders_waiting_and_pages() -> None:
    """fix-4 post-work (type-design review): a corrupt stored kind is a real
    defect — it pages the error topic and renders as the WAITING line rather
    than guessing a verdict (the `_verdict_kind` docstring's own contract;
    previously the fallback ran in tests with its output never asserted)."""
    from apps.doctor.features.board.render import doctor_status_line
    from apps.doctor.repositories.case_repo import CommittedVerdict
    from apps.doctor.services.board_service import _status_of

    cv = CommittedVerdict(
        round_no=1, kind="maybe-later", text="т", tail="", glyphs="🟢"
    )
    with structlog.testing.capture_logs() as logs:
        line = _status_of(cv)
    assert line == doctor_status_line(None, has_treatment=False)
    assert any(
        e["event"] == "doctor_verdict_kind_unknown" and e["log_level"] == "error"
        for e in logs
    )
