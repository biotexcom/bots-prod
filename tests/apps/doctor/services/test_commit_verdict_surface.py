"""ф5 §4.8 / G10: the commit chain after ✅.

The candidate event is the commit point — everything here is SURFACE, so the
order is fixed and the middle steps degrade instead of raising: a failed caption
repaint must not undo a verdict the doctor already gave. What a crash leaves
behind is healed by the rebuild (a committed case with no posted verdict
re-posts it). Since fix-4 (F2-59 §1) the record itself is never pinned.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import structlog
from aiogram.exceptions import TelegramNetworkError

import apps.doctor.services.board_service as board_service_module
from apps.doctor.config import DoctorGroupConfig, DoctorRegistry, DutyRow
from apps.doctor.models.case import DoctorCase
from apps.doctor.models.enums import (
    DoctorCaseEventType,
    DoctorDutyKind,
    DoctorGroupLabel,
    RoundKind,
)
from apps.doctor.models.snapshot import (
    CaseHeader,
    CaseRound,
    DoctorCaseSnapshot,
)
from apps.doctor.repositories.case_repo import CommittedVerdict
from apps.doctor.services.board_service import DoctorBoardService, RecordedVerdict
from apps.doctor.services.delivery import DeliveryItem
from libs.doctor_link import DoctorVerdictKind
from libs.telegram.media_albums import FilePair

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

_GROUP = -100_1
_THREAD = 42
_CASE_ID = 11


def _pinned_ids(sender: AsyncMock) -> list[int]:
    """Every message id that reached `pin_chat_message`, however it was passed."""
    ids: list[int] = []
    for c in sender.pin_chat_message.await_args_list:
        ids.extend(a for a in c.args if isinstance(a, int))
        ids.extend(v for v in c.kwargs.values() if isinstance(v, int))
    return ids


def _registry() -> DoctorRegistry:
    return DoctorRegistry(
        groups=(
            DoctorGroupConfig(
                group_db_id=1, tg_group_id=_GROUP, label=DoctorGroupLabel.DOCTOR_1
            ),
        ),
        duties=(
            DutyRow(
                duty_id=1,
                doctor_id=10,
                doctor_telegram_id=500,
                doctor_full_name="Иванова Наталья",
                duty=DoctorDutyKind.SURROGATE_VERDICT,
                group_db_id=1,
                tg_group_id=_GROUP,
                is_primary=True,
            ),
        ),
    )


def _snapshot(*, verdict_message_id: int | None = None) -> DoctorCaseSnapshot:
    return DoctorCaseSnapshot(
        header=CaseHeader(
            passport_file_id="pp",
            program="surrogate",
            girl_name="Каримова Камила",
            passport_name="Каримова Камила",
            manager="Айнура",
        ),
        rounds=[
            CaseRound(
                no=1,
                kind=RoundKind.PRIMARY,
                send_id=5,
                board_card_message_id=100,
                topic_card_message_id=200,
                verdict_message_id=verdict_message_id,
            )
        ],
    )


def _case() -> DoctorCase:
    return DoctorCase(
        id=_CASE_ID,
        contact_id=77,
        doctor_id=10,
        topic_thread_id=_THREAD,
        pending_question=False,
        last_activity_at=datetime(2026, 7, 14, tzinfo=UTC),
    )


def _service(
    *, case_repo: AsyncMock, sender: AsyncMock, topics: AsyncMock | None = None
) -> DoctorBoardService:
    return DoctorBoardService(
        registry=_registry(),
        case_repo=case_repo,
        topics=topics or AsyncMock(),
        sender=sender,
        delivered=AsyncMock(),
    )


def _case_repo(**over: object) -> AsyncMock:
    repo = AsyncMock()
    repo.get.return_value = _case()
    repo.read_snapshot.return_value = _snapshot()
    repo.has_verdict_committed.return_value = False
    repo.latest_verdict_committed.return_value = None
    repo.apply_to_snapshot.return_value = _snapshot()
    for k, v in over.items():
        getattr(repo, k).return_value = v
    return repo


async def _commit(service: DoctorBoardService) -> None:
    await service.commit_verdict_surface(
        case_id=_CASE_ID,
        thread_id=_THREAD,
        verdict=RecordedVerdict(
            text="Вердикт: сначала лечение.",
            kind=DoctorVerdictKind.CURE_FIRST,
            has_treatment=True,
            has_analyses=True,
        ),
        actor_id=500,
    )


async def test_commit_chain_runs_in_the_fixed_order() -> None:
    repo = _case_repo()
    sender = AsyncMock()
    sender.send_message.return_value = MagicMock(message_id=777)
    calls: list[str] = []

    def _records(step: str, result: Any = None) -> Callable[..., Any]:
        """A side-effect that logs the step into `calls`, then returns `result`."""

        def _side(*_a: Any, **_k: Any) -> Any:
            calls.append(step)
            return result

        return _side

    sender.send_message.side_effect = _records("post", MagicMock(message_id=777))
    sender.pin_chat_message.side_effect = _records("pin")
    sender.edit_message_caption.side_effect = _records("caption")
    sender.edit_forum_topic.side_effect = _records("title")
    repo.apply_to_snapshot.side_effect = _records(
        "snapshot", _snapshot(verdict_message_id=777)
    )
    repo.insert_event.side_effect = _records("event")

    await _commit(_service(case_repo=repo, sender=sender))

    # Owner revision 2026-07-18: step 1 POSTS the record fresh (the pressed
    # confirm was deleted at the press — nothing to edit).
    assert calls[0] == "post"
    assert "pin" not in calls  # fix-4 F2-59 §1: a verdict is never pinned
    assert calls.index("snapshot") < calls.index("event")  # event last (G10)
    assert calls.index("caption") < calls.index("snapshot")
    assert "title" in calls
    sender.edit_message_text.assert_not_awaited()  # edit-in-place is dead
    assert repo.insert_event.await_args.args[1] is DoctorCaseEventType.VERDICT_COMMITTED
    payload = repo.insert_event.await_args.args[2]
    assert payload["round_no"] == 1
    assert payload["kind"] == "cure_first"
    assert payload["text"] == "Вердикт: сначала лечение."
    assert payload["tail"] == "· 🤒🧪 Лечение и анализы"
    assert payload["glyphs"] == "🤒🧪"


async def test_the_retitle_is_a_forced_two_step_rename() -> None:
    """Live 2026-08-17: a single rename reported ok while every client kept the
    stale 🔵 title — only a PAIR of renames (bare intermediate, then the glyph
    name) provably pushed the fresh title out. TOPIC_NOT_MODIFIED on a leg is
    a no-op, never a failure of the commit chain."""
    from aiogram.exceptions import TelegramBadRequest

    repo = _case_repo()
    sender = AsyncMock()
    sender.send_message.return_value = MagicMock(message_id=777)
    sender.edit_forum_topic.side_effect = [
        TelegramBadRequest(
            method=MagicMock(), message="Bad Request: TOPIC_NOT_MODIFIED"
        ),
        None,
    ]

    with patch.object(board_service_module, "_RETITLE_PUSH_GAP_S", 0):
        await _commit(_service(case_repo=repo, sender=sender))

    names = [c.kwargs["name"] for c in sender.edit_forum_topic.await_args_list]
    assert len(names) == 2
    assert not names[0].startswith("🤒")  # bare intermediate — no glyphs
    assert names[1].startswith("🤒🧪")  # the verdict glyphs land second
    # the swallowed TOPIC_NOT_MODIFIED never blocked the commit event
    assert repo.insert_event.await_args.args[1] is DoctorCaseEventType.VERDICT_COMMITTED


async def test_record_posts_fresh_into_the_topic_and_never_pins() -> None:
    """Owner revision 2026-07-18: the record is ALWAYS a fresh post — the
    confirm screen left the group at the press. fix-4 F2-59 §1: and it is
    NEVER pinned. «Закреплённой в теме остаётся только карточка девушки;
    вердикты — обычные сообщения диалога.»"""
    repo = _case_repo()
    sender = AsyncMock()
    sender.send_message.return_value = MagicMock(message_id=999)
    with structlog.testing.capture_logs() as logs:
        await _commit(_service(case_repo=repo, sender=sender))
    assert any(e["event"] == "doctor_verdict_record_posted" for e in logs)
    sender.send_message.assert_awaited_once()
    # f8b post-work (coverage): no evidence cited -> no album send at all.
    sender.send_media_group.assert_not_awaited()
    sender.send_photo.assert_not_awaited()
    kw = sender.send_message.await_args.kwargs
    assert kw["message_thread_id"] == _THREAD
    assert kw["text"] == "Вердикт: сначала лечение."
    sender.pin_chat_message.assert_not_awaited()
    repo.insert_event.assert_awaited_once()


async def test_the_verdict_id_never_joins_the_pin_bookkeeping() -> None:
    """`pinned_message_ids` is the PIN ledger — an id that was never pinned in
    it would mislead every later reader."""
    repo = _case_repo()
    sender = AsyncMock()
    sender.send_message.return_value = MagicMock(message_id=999)
    await _commit(_service(case_repo=repo, sender=sender))
    mutate = repo.apply_to_snapshot.await_args.args[1]
    assert 999 not in mutate(_snapshot()).pinned_message_ids


async def test_commit_verdict_posts_evidence_album_after_the_record() -> None:
    # f8b §4.9: the verdict record keeps its evidence album, posted right after
    # the record itself (fix-4 F2-59 §1 removed the pin that used to sit between).
    repo = _case_repo()
    sender = AsyncMock()
    calls: list[str] = []

    def _record_post(*a: Any, **k: Any) -> MagicMock:
        calls.append("post")
        return MagicMock(message_id=999)

    def _record_album(*a: Any, **k: Any) -> list[MagicMock]:
        calls.append("album")
        return [MagicMock(message_id=1)]

    sender.send_message.side_effect = _record_post
    sender.pin_chat_message.side_effect = lambda *a, **k: calls.append("pin")
    sender.send_media_group.side_effect = _record_album
    await service_commit_with_evidence(
        _service(case_repo=repo, sender=sender),
        evidence=[("p1", "photo"), ("p2", "photo")],
    )
    # order: record post → album, with no pin between them any more
    assert calls == ["post", "album"]
    sender.send_media_group.assert_awaited_once()


async def test_commit_verdict_album_failure_degrades() -> None:
    # A Telegram failure on the album degrades LOUD — the record chain completes.
    repo = _case_repo()
    sender = AsyncMock()
    sender.send_message.return_value = MagicMock(message_id=999)
    sender.send_photo.side_effect = TelegramNetworkError(
        method=MagicMock(), message="down"
    )
    with structlog.testing.capture_logs() as logs:
        await service_commit_with_evidence(
            _service(case_repo=repo, sender=sender), evidence=[("p1", "photo")]
        )
    assert any(e["event"] == "doctor_verdict_album_failed" for e in logs)
    repo.insert_event.assert_awaited_once()  # the VERDICT_COMMITTED event still landed


async def service_commit_with_evidence(
    service: DoctorBoardService, *, evidence: list[FilePair]
) -> None:
    await service.commit_verdict_surface(
        case_id=_CASE_ID,
        thread_id=_THREAD,
        verdict=RecordedVerdict(
            text="Вердикт: не годна.",
            kind=DoctorVerdictKind.CURE_FIRST,
            has_treatment=True,
            has_analyses=True,
        ),
        actor_id=500,
        evidence=evidence,
    )


# fix-4 F2-59 §1 RETIRED the two pin-degrade guards that stood here
# (`test_a_failed_pin_degrades_and_the_chain_continues` /
# `test_a_transient_pin_failure_also_degrades`): they guarded the verdict PIN's
# degrade path, and the verdict is no longer pinned at all. The behaviour they
# protected — a surface failure must never undo a committed verdict — is still
# guarded by the caption-repaint degrade tests below, which cover the
# repaint that replaced the pin as the chain's fragile middle step
# (`test_a_transient_caption_failure_does_not_cost_the_verdict_event`).


async def test_rebuild_reposts_a_committed_verdict_that_never_reached_the_topic() -> (
    None
):
    # G10 residual: a crash between the event and the pin leaves a decided case
    # with no verdict in the topic. The rebuild is the heal.
    repo = _case_repo()
    repo.read_snapshot.return_value = _snapshot(verdict_message_id=None)
    repo.latest_verdict_committed.return_value = CommittedVerdict(
        round_no=1,
        kind="rejected",
        text="Вердикт: не подходит.",
        tail="· 🔴 Не подходит",
        glyphs="🔴",
    )
    repo.has_verdict_committed.return_value = True
    sender = AsyncMock()
    sender.send_message.return_value = MagicMock(message_id=888)
    topics = AsyncMock()
    topics.ensure_personal_topic.return_value = 99  # a NEW thread → rebuild path

    await _service(case_repo=repo, sender=sender, topics=topics).ensure_topic(
        _CASE_ID, operator_id=0
    )

    posted = [c.kwargs["text"] for c in sender.send_message.await_args_list]
    assert "Вердикт: не подходит." in posted
    sender.pin_chat_message.assert_awaited()
    # fix-4 post-work (mutation-proven gap): the generic assert above is
    # satisfied by the ANCHOR pin alone — pin down that the re-posted verdict
    # message (888) itself is NEVER pinned on the rebuild path (F2-59 §1).
    assert 888 not in _pinned_ids(sender)
    # and the anchor keyboard is the decided one — no kind buttons (G6)
    anchor_kb = sender.send_photo.await_args.kwargs["reply_markup"]
    assert [b.text for row in anchor_kb.inline_keyboard for b in row] == ["📋 Список"]


async def test_rebuild_does_not_repost_a_verdict_that_is_already_there() -> None:
    repo = _case_repo()
    repo.read_snapshot.return_value = _snapshot(verdict_message_id=777)
    repo.latest_verdict_committed.return_value = CommittedVerdict(
        round_no=1,
        kind="approved",
        text="Вердикт: подходит.",
        tail="· 🟢 Подходит",
        glyphs="🟢",
    )
    repo.has_verdict_committed.return_value = True
    sender = AsyncMock()
    topics = AsyncMock()
    topics.ensure_personal_topic.return_value = 99

    await _service(case_repo=repo, sender=sender, topics=topics).ensure_topic(
        _CASE_ID, operator_id=0
    )

    posted = [c.kwargs.get("text") for c in sender.send_message.await_args_list]
    assert "Вердикт: подходит." not in posted


async def test_rebuild_does_not_repost_round_ones_verdict_into_an_open_round_two() -> (
    None
):
    """The heal is round-scoped. A repeat girl opens round 2 with no verdict yet;
    if the topic is swept and rebuilt, re-posting round 1's committed verdict
    would show the doctor a decision that was never given for the round he is
    looking at. Both prior rebuild tests had a single round, so dropping the
    `cv.round_no != latest.no` guard kept the suite green."""
    repo = _case_repo()
    decided = _snapshot(verdict_message_id=777).rounds[0]
    open_round = CaseRound(
        no=2,
        kind=RoundKind.PRIMARY,
        send_id=6,
        board_card_message_id=101,
        topic_card_message_id=201,
        verdict_message_id=None,  # ← round 2 is still open
    )
    repo.read_snapshot.return_value = _snapshot(verdict_message_id=777).model_copy(
        update={"rounds": [decided, open_round]}
    )
    repo.latest_verdict_committed.return_value = CommittedVerdict(
        round_no=1,  # ← the OLD round's verdict
        kind="rejected",
        text="Вердикт: не подходит.",
        tail="· 🔴 Не подходит",
        glyphs="🔴",
    )
    repo.has_verdict_committed.return_value = False
    sender = AsyncMock()
    topics = AsyncMock()
    topics.ensure_personal_topic.return_value = 99  # a NEW thread → rebuild path

    await _service(case_repo=repo, sender=sender, topics=topics).ensure_topic(
        _CASE_ID, operator_id=0
    )

    posted = [c.kwargs.get("text") for c in sender.send_message.await_args_list]
    assert "Вердикт: не подходит." not in posted


async def test_a_transient_caption_failure_does_not_cost_the_verdict_event() -> None:
    """The repaint is SURFACE — it must degrade like the pin, or it takes the
    persistence with it.

    `_repaint_decided` edits the captions through `card_ops`, whose `_EDIT_ERRORS`
    deliberately does NOT swallow transients (that narrowness is the fire-and-forget
    contract — error-handling.md §5). So a network blip there used to propagate out
    of `commit_verdict_surface` and skip steps 5-6: the VERDICT_COMMITTED event was
    never written, `has_verdict_committed` stayed False forever, the kind buttons
    could resurrect on a decided case, and `_heal_verdict` — which keys on exactly
    that row — could never repair it. The verdict was posted and pinned, and yet
    invisible to every rebuild.
    """
    repo = _case_repo()
    sender = AsyncMock()
    sender.send_message.return_value = MagicMock(message_id=777)
    sender.edit_message_caption.side_effect = TelegramNetworkError(
        method=MagicMock(), message="connection reset"
    )

    with structlog.testing.capture_logs() as logs:
        await _commit(_service(case_repo=repo, sender=sender))

    assert any(e["event"] == "doctor_verdict_repaint_failed" for e in logs)
    repo.apply_to_snapshot.assert_awaited_once()  # step 5 still ran
    repo.insert_event.assert_awaited_once()  # step 6 — the rebuild's truth
    assert repo.insert_event.await_args.args[1] is DoctorCaseEventType.VERDICT_COMMITTED


async def test_a_transient_caption_failure_on_heal_still_records_the_id() -> None:
    """Same trap on the heal path, and worse: the verdict is ALREADY re-posted, so
    losing `verdict_message_id` makes the NEXT rebuild re-post it again — stacking
    a duplicate verdict into the topic on every sweep."""
    repo = _case_repo()
    repo.read_snapshot.return_value = _snapshot(verdict_message_id=None)
    repo.latest_verdict_committed.return_value = CommittedVerdict(
        round_no=1,
        kind="rejected",
        text="Вердикт: не подходит.",
        tail="· 🔴 Не подходит",
        glyphs="🔴",
    )
    repo.has_verdict_committed.return_value = True
    sender = AsyncMock()
    sender.send_message.return_value = MagicMock(message_id=888)
    sender.edit_message_caption.side_effect = TelegramNetworkError(
        method=MagicMock(), message="connection reset"
    )
    topics = AsyncMock()
    topics.ensure_personal_topic.return_value = 99  # a NEW thread → rebuild path

    with structlog.testing.capture_logs() as logs:
        await _service(case_repo=repo, sender=sender, topics=topics).ensure_topic(
            _CASE_ID, operator_id=0
        )

    assert any(e["event"] == "doctor_verdict_repaint_failed" for e in logs)
    repo.apply_to_snapshot.assert_awaited()  # the message id IS recorded
    # fix-4 post-work: the healed verdict (888) is never pinned either —
    # reintroducing the pin in `_heal_verdict` passed every test before this.
    assert 888 not in _pinned_ids(sender)


# ---- fix-1 T6: the ONE brain→human formatting boundary (F2-63) ----------------


async def test_verdict_record_posts_converted_html() -> None:
    """F2-63 live fact: «Вердикт: **подходит**» reached the doctor with raw
    asterisks — every brain-authored text passes the ONE converter."""
    repo = _case_repo()
    sender = AsyncMock()
    sender.send_message.return_value = MagicMock(message_id=777)
    service = _service(case_repo=repo, sender=sender)

    await service.commit_verdict_surface(
        case_id=_CASE_ID,
        thread_id=_THREAD,
        verdict=RecordedVerdict(
            text="Вердикт: **подходит**",
            kind=DoctorVerdictKind.APPROVED,
            has_treatment=False,
            has_analyses=False,
        ),
        actor_id=500,
    )

    kwargs = sender.send_message.await_args_list[0].kwargs
    assert kwargs["parse_mode"] == "HTML"
    assert "<b>подходит</b>" in kwargs["text"]
    assert "**" not in kwargs["text"]


async def test_doctor_album_caption_on_last_document() -> None:
    """F2-55 group half: a doctor pack's caption renders UNDER the album."""
    sender = AsyncMock()
    sender.send_media_group.return_value = [MagicMock(message_id=i) for i in (1, 2, 3)]
    service = _service(case_repo=_case_repo(), sender=sender)
    cfg = _registry().groups[0]
    items = tuple(
        DeliveryItem(
            file_id=f"document_{i}", kind="document", size_bytes=1, gs_uri=None
        )
        for i in range(3)
    )

    await service._post_album(cfg, _THREAD, items, "🩸 <b>Анализы</b>")

    media = sender.send_media_group.await_args.args[1]
    assert media[0].caption is None and media[1].caption is None
    assert media[2].caption == "🩸 <b>Анализы</b>"
    assert media[2].parse_mode == "HTML"


async def test_fresh_upload_records_the_response_file_id() -> None:
    """Clarify 9: a fresh-bytes upload gets a NEW id of the NEW type — the
    snapshot must record THAT id, or the next rebuild re-sends a photo id
    as a document and dies (the F2-28-доп-2 mechanism)."""
    sender = AsyncMock()
    reply = MagicMock(message_id=9)
    reply.document = MagicMock(file_id="document_fresh")
    reply.photo = None
    reply.video = None
    sender.send_media_group.return_value = [reply, reply]
    service = _service(case_repo=_case_repo(), sender=sender)
    cfg = _registry().groups[0]
    item = DeliveryItem(
        file_id="photo_1",
        kind="document",
        size_bytes=1,
        gs_uri="gs://b/1",
        upload_path="/tmp/x",
    )

    posted = await service._post_album(cfg, _THREAD, (item, item), "")

    assert all(p.file_id == "document_fresh" for p in posted)


async def test_photo_item_builds_an_input_media_photo() -> None:
    """F2-18: album entries are built BY ITEM KIND — a photo id must never
    be wrapped in an InputMediaDocument."""
    sender = AsyncMock()
    sender.send_media_group.return_value = [MagicMock(message_id=i) for i in (1, 2)]
    service = _service(case_repo=_case_repo(), sender=sender)
    cfg = _registry().groups[0]
    items = tuple(
        DeliveryItem(file_id=f"photo_{i}", kind="photo", size_bytes=1, gs_uri=None)
        for i in range(2)
    )

    await service._post_album(cfg, _THREAD, items, "")

    media = sender.send_media_group.await_args.args[1]
    assert [m.type for m in media] == ["photo", "photo"]
