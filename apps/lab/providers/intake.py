"""Lab-operator intake DI (design §1.2) — `LabIntakeService` and its collaborators.

lab-one §4.13 retired the intake brain and its two write tools: intake READS
(the eye) and routes in CODE, so `apps/lab/mcp_tools.py` is gone and nothing on
this surface registers a model-facing write any more. `LabIntakeService.record`
/ `.mark_collected` are still the write path — called directly, with every belt
around them untouched.

The module-top import of `libs.llm.mcp.tools.read_file` triggers its
self-registration (the lab dialog's one read tool). `LabIntakeService` stays
APP-scoped: the poller and the sweep reach it outside any request.
"""

from __future__ import annotations

import asyncpg
from aiogram import Bot
from aiogram.fsm.storage.base import BaseStorage
from dishka import AsyncContainer, Provider, Scope, provide
from redis.asyncio import Redis

import libs.llm.mcp.tools.read_file  # noqa: F401 — triggers read_file (unregistered in MED0)
from apps.lab.config import LabConfig
from apps.lab.features.board.templates import LabTransportMode
from apps.lab.providers.dialog import LabDialogProcessManager
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.repositories.lab_rooms_repo import LabRoomsRepository
from apps.lab.services.lab_intake_service import LabIntakeService
from libs.core.config import Settings
from libs.files.capture import FileCaptureService
from libs.files.repo import FilesRepository
from libs.flows.topic_turns import TopicTurnConductor
from libs.lab_link import CandidateLabSink
from libs.llm.capture.recorder import DialogRecorder
from libs.llm.engine.claude_pool import LabOperatorPool
from libs.llm.engine.document_reader import DocumentReaderService
from libs.llm.engine.normalizer_surface import (
    SURFACES,
    build_lab_operator_config,
    register_surface,
)
from libs.models.enums import Surface
from libs.rooms.feed import RoomFeed
from libs.rooms.mirror import RoomMirror
from libs.rooms.translator import GeminiTranslator
from libs.telegram.group_sender import GroupSender
from libs.vision.prefetch import VisionPrefetchService


class LabIntakeProvider(Provider):
    @provide(scope=Scope.APP)
    def intake_service(  # noqa: PLR0913
        self,
        settings: Settings,
        pool: asyncpg.Pool,
        bot: Bot,
        redis: Redis,
        container: AsyncContainer,
        storage: BaseStorage,
        operator_pool: LabOperatorPool,
        capture: FileCaptureService,
        sender: GroupSender,
        sink: CandidateLabSink,
        registry: dict[int, LabConfig],
        recorder: DialogRecorder,
        conductor: TopicTurnConductor,
        prefetcher: VisionPrefetchService,
        reader: DocumentReaderService,
        dialog: LabDialogProcessManager,
        translator: GeminiTranslator,
    ) -> LabIntakeService:
        brain_dir = settings.lab_operator_project_path
        if not brain_dir:
            # Fail loudly at resolution (cf. DocumentReaderProvider) — an empty cwd
            # would silently run the CLI in the process dir, not the operator brain.
            raise ValueError(
                "lab_operator_project_path is empty — set "
                "LAB_OPERATOR_PROJECT_PATH to the lab-operator brain bundle"
            )
        cfg = build_lab_operator_config(
            brain_dir=brain_dir,
            operator_pool=operator_pool,
            common_paths=(
                str(settings.ai_root / "common/rules/messaging.md"),
                str(settings.ai_root / "common/rules/conductor.md"),
                str(settings.ai_root / "common/rules/dialog-output.md"),
                # ф1 §4.23-B1: everything the lab group sees is Uzbek — the script
                # rule (incl. transliterating text copied from a form) has ONE home.
                str(settings.ai_root / "common/rules/uzbek-latin.md"),
            ),
        )
        if Surface.LAB_OPERATOR not in SURFACES:
            register_surface(cfg)
        return LabIntakeService(
            repo=LabRepository(pool),
            bot=bot,
            redis=redis,
            container=container,
            storage=storage,
            capture=capture,
            sender=sender,
            files=FilesRepository(pool),
            operator_pool=operator_pool,
            sink=sink,
            registry=registry,
            # T31: the repaint seam needs it to reach every room's pair.
            rooms=LabRoomsRepository(pool),
            # T38: the bot's own words reach BOTH rooms. Built inline from
            # APP-scope parts for the same reason the repository above is —
            # this service is APP-scoped and cannot hold a REQUEST instance.
            mirror=RoomMirror(
                sender=sender,
                feed=RoomFeed(pool),
                translator=translator,
                surfaces=LabRoomsRepository(pool),
            ),
            recorder=recorder,
            conductor=conductor,
            # lab-one §4.11: the key is already provided APP-scope by
            # `VisionProvider.vision_prefetch`, and `VisionProvider` is already
            # in `get_libs_providers()` — NO registration line is added anywhere
            # (DI §6's trap is about libs providers NOT self-registering; this
            # one is already listed).
            prefetcher=prefetcher,
            # lab-one §4.13: the live-read fallback when the prefetch missed.
            reader=reader,
            # lab-one §4.14: the TOPIC operator composes the all-normal summary
            # on the SAME session key as her dialog — same brain, memory hot.
            dialog=dialog,
            # lab-one §4.18: which transport this process actually has. An
            # empty base url means Telegram's own API, where the bytes stream
            # through us and stop at ~20 MB.
            transport=(
                LabTransportMode.CLOUD
                if not settings.lab.bot_api_base_url
                else LabTransportMode.LOCAL
            ),
        )
