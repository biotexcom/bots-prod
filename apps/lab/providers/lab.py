"""Lab DI providers (decision §5). The registry + TopicService are APP-scoped
(long-lived, config / infra-backed); the repository and the per-action services
are REQUEST-scoped like every other feature. TopicService is libs machinery
provided here for now — when the doctor conduit also needs it (MED-DOC) it moves
to libs untouched."""

from __future__ import annotations

from collections.abc import AsyncIterator

import asyncpg
from aiogram import Bot
from dishka import Provider, Scope, provide
from redis.asyncio import Redis

from apps.lab.adapters.collected_set import SnapshotCollectedSetReader
from apps.lab.adapters.lab_link import SendServiceLabDispatcher
from apps.lab.config import LabConfig, registry_from_partners
from apps.lab.repositories.lab_partners_repo import LabPartnersRepository
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.repositories.lab_rooms_repo import LabRoomsRepository
from apps.lab.services.board_service import BoardService
from apps.lab.services.lab_send_watchman import LabSendWatchmanService
from apps.lab.services.passport_photo_source import PassportPhotoSource
from apps.lab.services.send_service import SendService, SurfaceDeps
from apps.lab.services.topic_sweep_source import LabOverdueTopicSource
from libs.files.repo import FilesRepository
from libs.flows.delivered_refs import DeliveredRefsRepo
from libs.flows.observer_protocols import ProposalStateReader
from libs.lab_link import CandidateLabSink, CollectedSetReader, LabDispatcher
from libs.rooms.feed import RoomFeed
from libs.rooms.mirror import RoomMirror
from libs.rooms.models import OwnerKind
from libs.rooms.repo import RoomsRepository
from libs.rooms.translator import GeminiTranslator
from libs.telegram.group_sender import GroupSender
from libs.topics.topic_service import TopicService


class LabProvider(Provider):
    @provide(scope=Scope.APP)
    async def registry(self, pool: asyncpg.Pool) -> AsyncIterator[dict[int, LabConfig]]:
        # yield, not return — DI rule §4: ALL APP-scoped resources use yield.
        # Startup snapshot: adding a lab = INSERT + restart, no deploy. Empty
        # table → empty registry → the lab router matches no chats (exactly
        # the old unbound `.env` behaviour).
        rows = await LabPartnersRepository(pool).active()
        # A lab is a PAIR of rooms since T24: the registry joins call_bot.rooms,
        # and a lab with no room rows is absent rather than roomless.
        room_rows = await RoomsRepository(pool).active_for(OwnerKind.LAB)
        yield registry_from_partners(rows, room_rows)

    @provide(scope=Scope.REQUEST)
    def lab_partners_repo(self, pool: asyncpg.Pool) -> LabPartnersRepository:
        return LabPartnersRepository(pool)

    @provide(scope=Scope.REQUEST)
    def lab_dispatcher(
        self, send_service: SendService, board_service: BoardService
    ) -> LabDispatcher:
        # The lab-side implementation of the ONLY potential→lab seam (§4.10).
        return SendServiceLabDispatcher(send_service, board_service=board_service)

    @provide(scope=Scope.APP)
    def topic_service(self, sender: GroupSender, redis: Redis) -> TopicService:
        # The lab's topic actions ride the paced sender (design §4.1) — topic
        # creation and rebuild share the same 20/min group budget.
        return TopicService(sender, redis)

    @provide(scope=Scope.REQUEST)
    def lab_repo(self, pool: asyncpg.Pool) -> LabRepository:
        return LabRepository(pool)

    @provide(scope=Scope.REQUEST)
    def lab_rooms_repo(self, pool: asyncpg.Pool) -> LabRoomsRepository:
        # T30: where a send's card and topic live in EACH room.
        return LabRoomsRepository(pool)

    @provide(scope=Scope.REQUEST)
    def room_mirror(
        self,
        sender: GroupSender,
        feed: RoomFeed,
        translator: GeminiTranslator,
        rooms: LabRoomsRepository,
    ) -> RoomMirror:
        """T35: the seam that carries a human line into the twin room.

        REQUEST scope like the repositories it composes; the translator it holds
        is the APP-scoped Gemini bundle, injected as the concrete type because
        there is exactly one implementation of the port (rule of three)."""
        return RoomMirror(
            sender=sender, feed=feed, translator=translator, surfaces=rooms
        )

    @provide(scope=Scope.APP)
    def passport_photo_source(
        self, pool: asyncpg.Pool, bot: Bot
    ) -> PassportPhotoSource:
        # APP scope: stateless over the shared Pool + Bot, and the watchman
        # (also APP) posts board cards outside any request.
        return PassportPhotoSource(files=FilesRepository(pool), bot=bot)

    @provide(scope=Scope.APP)
    def collected_set_reader(self, pool: asyncpg.Pool) -> CollectedSetReader:
        # APP scope: the doctor dispatch reads it outside any request (sink f&f /
        # sweep) — pool-only, the LabSinkProvider / DI §15 precedent.
        return SnapshotCollectedSetReader(pool)

    @provide(scope=Scope.REQUEST)
    def send_surfaces(
        self,
        board_service: BoardService,
        photo_source: PassportPhotoSource,
        rooms: LabRoomsRepository,
    ) -> SurfaceDeps:
        # T30: the three collaborators that put a send's cards on screen, bundled
        # so `send_service` below stays inside the house argument cap.
        return SurfaceDeps(
            board=board_service, photo_source=photo_source, rooms=rooms
        )

    @provide(scope=Scope.REQUEST)
    def send_service(
        self,
        repo: LabRepository,
        sender: GroupSender,
        registry: dict[int, LabConfig],
        topic_service: TopicService,
        sink: CandidateLabSink,
        surfaces: SurfaceDeps,
    ) -> SendService:
        # The sink port is resolvable at REQUEST scope because LabSinkProvider
        # registers it at APP scope (Task 6, Gemini F1 note). board_service backs
        # F2-32's lazy topic trigger (mark_came → open_topic); no cycle since
        # BoardService never depends on SendService. The raw `Bot` left this
        # signature at T33: it existed ONLY for the reschedule's card delete,
        # and a reschedule deletes nothing now — every write here rides the
        # paced GroupSender (`test_no_direct_group_io`).
        return SendService(
            repo=repo,
            sender=sender,
            registry=registry,
            topic_service=topic_service,
            sink=sink,
            surfaces=surfaces,
        )

    @provide(scope=Scope.REQUEST)
    def board_service(
        self,
        repo: LabRepository,
        topic_service: TopicService,
        sender: GroupSender,
        registry: dict[int, LabConfig],
        delivered: DeliveredRefsRepo,
        photo_source: PassportPhotoSource,
    ) -> BoardService:
        return BoardService(
            repo=repo,
            topic_service=topic_service,
            sender=sender,
            registry=registry,
            delivered=delivered,
            photo_source=photo_source,
        )

    @provide(scope=Scope.REQUEST)
    def overdue_source(
        self,
        repo: LabRepository,
        registry: dict[int, LabConfig],
        delivered: DeliveredRefsRepo,
        proposals: ProposalStateReader,
    ) -> LabOverdueTopicSource:
        # Both new deps already resolve from `get_libs_providers()`
        # (DeliveredRefsProvider / ObserverProposalsProvider) — no registration
        # line is added anywhere (DI §6's trap).
        return LabOverdueTopicSource(
            repo, registry, delivered=delivered, proposals=proposals
        )

    @provide(scope=Scope.APP)
    def lab_send_watchman(
        self,
        pool: asyncpg.Pool,
        sender: GroupSender,
        registry: dict[int, LabConfig],
        topic_service: TopicService,
        sink: CandidateLabSink,
        delivered: DeliveredRefsRepo,
        photo_source: PassportPhotoSource,
    ) -> LabSendWatchmanService:
        # F2-29: binds the WATCHMAN to send_service's bound method, not the
        # SendService instance itself — lab_send_watchman.py never imports
        # send_service.py at all (no TYPE_CHECKING cycle to manage).
        # APP scope (the DoctorDispatchProvider precedent): scheduled_jobs opens
        # a fresh request context every 2-min tick, and the service's _pages
        # de-dup dict must live ACROSS ticks or a stuck row pages every sweep
        # (F2-01 "page once"). APP cannot depend on REQUEST, so the repo/board/
        # send-service graph is constructed inline from APP resources — keep in
        # sync with the send_service/board_service providers above.
        repo = LabRepository(pool)
        rooms = LabRoomsRepository(pool)
        board = BoardService(
            repo=repo,
            topic_service=topic_service,
            sender=sender,
            registry=registry,
            delivered=delivered,
            photo_source=photo_source,
            # T32: the sweep's `ensure_topic_anchor` anchors her topic in EVERY
            # room, and it reads the per-room surface rows to know which are
            # still missing — without this it would only ever see the primary.
            rooms=rooms,
        )
        send_service = SendService(
            repo=repo,
            sender=sender,
            registry=registry,
            topic_service=topic_service,
            sink=sink,
            surfaces=SurfaceDeps(
                board=board, photo_source=photo_source, rooms=rooms
            ),
        )
        return LabSendWatchmanService(
            repo,
            send_service.ensure_send_surface,
            # fix-3 §4.16: the sweep also finishes topics the press bound and
            # left anchorless.
            ensure_anchor=board.ensure_topic_anchor,
        )
