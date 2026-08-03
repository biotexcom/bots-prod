"""Lab-operator intake DI (design §1.2) — the operator manager + LabIntakeService,
plus the LIVE tool registration MED0 deferred.

The module-top imports of `apps.lab.mcp_tools` and
`libs.llm.mcp.tools.read_file` trigger their self-registration (MED0 ships
neither live in prod; LAB2 is the first caller
surface). `LabIntakeService` is APP-scoped because the MCP `record_analysis` tool
resolves it from `ctx.container` = the APP parent AFTER the request closed (the
MCP1 lesson) — its repository/operator/bot/redis are all reachable at APP scope.
"""

from __future__ import annotations

import asyncpg
from aiogram import Bot
from aiogram.fsm.storage.base import BaseStorage
from dishka import AsyncContainer, Provider, Scope, provide
from redis.asyncio import Redis

import apps.lab.mcp_tools  # noqa: F401 — triggers record_analysis + mark_collected
import libs.llm.mcp.tools.read_file  # noqa: F401 — triggers read_file (unregistered in MED0)
from apps.lab.config import LabConfig
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.lab_intake_service import LabIntakeService
from libs.core.config import Settings
from libs.files.capture import FileCaptureService
from libs.files.repo import FilesRepository
from libs.flows.topic_turns import TopicTurnConductor
from libs.lab_link import CandidateLabSink
from libs.llm.capture.recorder import DialogRecorder
from libs.llm.engine.claude_pool import LabOperatorPool
from libs.llm.engine.claude_process_manager import ClaudeProcessManager
from libs.llm.engine.normalizer_surface import (
    SURFACES,
    build_lab_operator_config,
    register_surface,
)
from libs.models.enums import Surface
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
        operator = ClaudeProcessManager(
            cwd=cfg.brain_dir,
            brain_dir=cfg.brain_dir,
            common=cfg.common,
            disallowed_tools=cfg.disallowed_tools,
            tools=cfg.tools,
            model=cfg.model,
            session_store=None,  # memory-less; STATE rebuilt from the DB snapshot
            pool=cfg.pool,
            recorder=recorder,
            surface=Surface.LAB_OPERATOR,
        )
        return LabIntakeService(
            repo=LabRepository(pool),
            operator=operator,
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
            recorder=recorder,
            conductor=conductor,
            # lab-one §4.11: the key is already provided APP-scope by
            # `VisionProvider.vision_prefetch`, and `VisionProvider` is already
            # in `get_libs_providers()` — NO registration line is added anywhere
            # (DI §6's trap is about libs providers NOT self-registering; this
            # one is already listed).
            prefetcher=prefetcher,
        )
