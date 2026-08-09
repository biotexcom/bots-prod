"""E2E — a clean batch costs ZERO Claude turns and says NOTHING (§4.13/§4.15).

This is the phase's headline claim, and it is the one a future refactor is most
likely to break silently: a re-introduced brain call still produces correct
slots, so every other test would stay green while the cost and the latency
quietly came back. So the assertion here is not «the slots filled» — it is
«the slots filled AND nobody was asked AND nobody was told».

The eye is stubbed (it is an external boundary, testing.md §25); the matcher,
`apply_slotting`, the snapshot writes and the card sync are all REAL.
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import asyncpg
import pytest
from aiogram import Bot
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import AsyncContainer, Provider, Scope, make_async_container, provide
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis

from apps.lab.config import LabConfig
from apps.lab.features.board.panels import panel_items
from apps.lab.models.enums import FileVerdict, LabProgram
from apps.lab.models.snapshot import build_initial_snapshot
from apps.lab.providers.dialog import LabDialogProcessManager
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.lab_intake_service import LabIntakeService
from libs.files.capture import CaptureResult
from libs.files.repo import FilesRepository
from libs.llm.engine.claude_pool import LabOperatorPool
from libs.llm.engine.document_reader import DocumentFacts
from libs.models.enums import FileCategory
from libs.telegram.group_sender import GroupSender
from libs.vision.prompt import DocType
from libs.vision.reader import FileRef
from tests.apps.lab.conftest import one_room

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]

LAB_ID = 7
GROUP_ID = -100
THREAD_ID = 5
GIRL = "Rahmonova Malika"
REGISTRY = {LAB_ID: LabConfig(lab_id=LAB_ID, name="L", rooms=one_room(GROUP_ID))}


async def _instant(_seconds: float) -> None:
    """Sender sleeper stub — never wait real time (testing.md §14)."""


class _Eye:
    """Reads a clean, correctly-named form — one printed analysis per call.

    It counts its reads, so the test can tell «the eye looked N times» apart
    from «a brain was consulted», which is the whole point below.
    """

    def __init__(self, printed: tuple[str, ...]) -> None:
        self._printed = printed
        self.reads = 0

    async def read(
        self,
        *,
        telegram_id: int,
        prompt: str,
        file_id: str,
        surface: object,
        response_schema: object | None = None,
    ) -> DocumentFacts:
        name = self._printed[self.reads % len(self._printed)]
        self.reads += 1
        return DocumentFacts(
            doc_type=DocType.ANALYSIS_FORM.value,
            structured={"patient_name": GIRL, "analyses": [{"name": name}]},
            parse_ok=True,
        )


class _Provider(Provider):
    def __init__(self, *, pool: asyncpg.Pool, eye: _Eye, bot: Bot, dialog: AsyncMock):
        super().__init__()
        self._pool = pool
        self._eye = eye
        self._bot = bot
        self._dialog = dialog

    @provide(scope=Scope.APP)
    def intake(self, container: AsyncContainer) -> LabIntakeService:
        capture = AsyncMock()
        ref = FileRef(gs_uri="gs://b/k", mime="image/jpeg", file_id="x")
        capture.capture.return_value = ref
        capture.capture_and_classify.return_value = CaptureResult(
            ref, 1, FileCategory.ANALYSIS_FORM
        )
        return LabIntakeService(
            repo=LabRepository(self._pool),
            bot=self._bot,
            redis=FakeRedis(server=FakeServer(), decode_responses=True),
            container=container,
            storage=MemoryStorage(),
            capture=capture,
            sender=GroupSender(self._bot, sleeper=_instant),
            files=FilesRepository(self._pool),
            operator_pool=LabOperatorPool("lab-op", asyncio.Semaphore(2)),
            reader=self._eye,  # type: ignore[arg-type]
            dialog=self._dialog,
        )


async def _harness(
    db_pool: asyncpg.Pool, printed: tuple[str, ...]
) -> tuple[LabIntakeService, LabRepository, AsyncMock, _Eye, AsyncMock, int]:
    repo = LabRepository(db_pool)
    send_id = await repo.create_send(
        lab_id=LAB_ID, program=LabProgram.DONOR, passport_file_id="p"
    )
    await repo.set_snapshot(send_id, build_initial_snapshot(LabProgram.DONOR, GIRL))
    await repo.set_topic_thread(send_id, THREAD_ID, restored=False, created_by=1)
    await repo.mark_came(send_id, created_by=1)

    eye = _Eye(printed)
    bot = AsyncMock(spec=Bot)
    bot.send_message.return_value = MagicMock(message_id=999)
    bot.get_file = AsyncMock(return_value=SimpleNamespace(file_path="photos/rel.jpg"))
    dialog = AsyncMock(spec=LabDialogProcessManager)
    container = make_async_container(
        _Provider(pool=db_pool, eye=eye, bot=bot, dialog=dialog)
    )
    svc = await container.get(LabIntakeService)
    return svc, repo, bot, eye, dialog, send_id


def _donor_slot_names(n: int) -> tuple[str, ...]:
    """The first N analysis slots of the donor panel, by their PRINTED display —
    the string a real form would carry."""
    return tuple(item.display for item in panel_items(LabProgram.DONOR)[:n])


async def _drop(svc: LabIntakeService, send_id: int, file_id: str) -> bool:
    return await svc.intake_file(
        send_id=send_id,
        file_id=file_id,
        file_kind="photo",
        group_id=GROUP_ID,
        thread_id=THREAD_ID,
        operator_id=9,
        mime="image/jpeg",
        source_message_id=int(file_id[1:]) if file_id[1:].isdigit() else 1,
    )


async def test_a_clean_batch_spends_no_claude_turn_and_posts_no_message(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    printed = _donor_slot_names(4)
    svc, repo, bot, eye, dialog, send_id = await _harness(db_pool, printed)

    for i in range(len(printed)):
        assert await _drop(svc, send_id, f"f{i}") is True

    # 1. Every file filled its slot — the work actually happened.
    snap = await repo.read_snapshot(send_id)
    filled = {s.panel_item for s in snap.slots if s.filled}
    assert len(filled) == len(printed), f"expected {len(printed)} filled, got {filled}"

    # 2. The eye looked once per file, and NOTHING else was consulted. A brain
    #    call here would still fill the slots, which is exactly why it needs its
    #    own assertion rather than being inferred from the snapshot.
    assert eye.reads == len(printed)
    dialog.send.assert_not_called()
    dialog.assert_not_awaited()

    # 3. Not one message in the topic (§4.15). The card is the confirmation.
    bot.send_message.assert_not_awaited()


async def test_the_card_reaches_N_over_M_without_a_single_reply(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    """The operator's ONLY feedback for a clean batch is the counter moving, so
    it has to be right — a silent intake with a stale card would leave the lab
    with no signal at all."""
    printed = _donor_slot_names(3)
    svc, repo, bot, _eye, _dialog, send_id = await _harness(db_pool, printed)

    before = await repo.read_snapshot(send_id)
    assert not any(s.filled for s in before.slots)
    total = len(before.slots)

    for i in range(len(printed)):
        await _drop(svc, send_id, f"f{i}")

    after = await repo.read_snapshot(send_id)
    assert sum(1 for s in after.slots if s.filled) == len(printed)
    assert len(after.slots) == total, "the panel itself must not change"
    bot.send_message.assert_not_awaited()


async def test_every_accepted_file_still_leaves_its_trail_row(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    """Silence is not amnesia (§4.15). The reply is gone; the record is not —
    the trail still answers «what happened to this file, and why», which is what
    the operator asks when a slot looks wrong."""
    printed = _donor_slot_names(2)
    svc, repo, _bot, _eye, _dialog, send_id = await _harness(db_pool, printed)

    for i in range(len(printed)):
        await _drop(svc, send_id, f"f{i}")

    snap = await repo.read_snapshot(send_id)
    trail = {t.file_id: t for t in snap.trail}
    assert set(trail) == {"f0", "f1"}
    for entry in trail.values():
        assert entry.verdict is FileVerdict.ACCEPTED
        # The «what I saw» line is CODE-composed now, and it must still be
        # populated — it is what the trail is read for.
        assert GIRL in entry.seen_description


async def test_a_re_sent_file_costs_no_second_read(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    """Row 26's known-file reuse, which only pays off if it truly skips the eye.

    The real shape: the SAME photo arrives again under a NEW Telegram file id —
    a forward, a re-upload, the operator scrolling back and sending it once more.
    Telegram gives it a fresh id, so only the bytes tie the two together, and
    without the reuse probe the clinic would pay to read the same sheet twice.
    """
    printed = _donor_slot_names(1)
    svc, repo, bot, eye, _dialog, send_id = await _harness(db_pool, printed)

    # Capture is mocked (an external boundary), so the `files` rows the probe
    # reads do not really exist — stub the two lookups it makes, with the SAME
    # content hash for both ids. That is exactly what a real capture of
    # identical bytes would produce.
    svc._files = AsyncMock(spec=FilesRepository)
    svc._files.by_telegram_file_id.return_value = SimpleNamespace(
        id=1, gs_uri="gs://b/k", category=FileCategory.ANALYSIS_FORM, content_hash="h1"
    )
    svc._files.telegram_ids_by_hash.return_value = ["f0"]

    await _drop(svc, send_id, "f0")
    reads_after_first = eye.reads
    assert reads_after_first == 1
    posts_after_first = bot.send_message.await_count

    await _drop(svc, send_id, "f0-again")

    assert eye.reads == reads_after_first, "the re-send must not be read again"
    snap = await repo.read_snapshot(send_id)
    assert sum(1 for s in snap.slots if s.filled) == 1, "the slot keeps its first file"
    # Owner 2026-08-09: the duplicate is recorded as a fact for the BRAIN to
    # word — the seam itself posts no template reply.
    assert bot.send_message.await_count == posts_after_first
    assert any(t.verdict is FileVerdict.DUPLICATE for t in snap.trail)
