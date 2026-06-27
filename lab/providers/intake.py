"""Lab-operator intake DI (design §1.2) — the operator manager + LabIntakeService,
plus the LIVE tool registration MED0 deferred.

The module-top imports of `lab.mcp_tools` and `libs.mcp.tools.read_file` trigger
their self-registration (MED0 ships neither live in prod; LAB2 is the first caller
surface). `LabIntakeService` is APP-scoped because the MCP `record_analysis` tool
resolves it from `ctx.container` = the APP parent AFTER the request closed (the
MCP1 lesson) — its repository/operator/bot/redis are all reachable at APP scope.
"""

from __future__ import annotations

import asyncpg
from aiogram import Bot
from dishka import AsyncContainer, Provider, Scope, provide
from redis.asyncio import Redis

import lab.mcp_tools  # noqa: F401 — triggers record_analysis + mark_collected
import libs.mcp.tools.read_file  # noqa: F401 — triggers read_file (unregistered in MED0)
from lab.repositories.lab_repo import LabRepository
from lab.services.lab_intake_service import LabIntakeService
from libs.config import Settings
from libs.models.enums import Surface
from libs.services.claude_pool import LabOperatorPool
from libs.services.claude_process_manager import ClaudeProcessManager
from libs.services.normalizer_surface import (
    SURFACES,
    build_lab_operator_config,
    register_surface,
)


class LabIntakeProvider(Provider):
    @provide(scope=Scope.APP)
    def intake_service(
        self,
        settings: Settings,
        pool: asyncpg.Pool,
        bot: Bot,
        redis: Redis,
        container: AsyncContainer,
        operator_pool: LabOperatorPool,
    ) -> LabIntakeService:
        bundle_dir = settings.lab_operator_project_path
        if not bundle_dir:
            # Fail loudly at resolution (cf. DocumentReaderProvider) — an empty cwd
            # would silently run the CLI in the process dir, not the operator brain.
            raise ValueError(
                "lab_operator_project_path is empty — set "
                "LAB_OPERATOR_PROJECT_PATH to the lab-operator brain bundle"
            )
        cfg = build_lab_operator_config(
            bundle_dir=bundle_dir, operator_pool=operator_pool
        )
        if Surface.LAB_OPERATOR not in SURFACES:
            register_surface(cfg)
        operator = ClaudeProcessManager(
            cwd=cfg.bundle_dir,
            tools=cfg.tools,
            model=cfg.model,
            session_store=None,  # memory-less; STATE rebuilt from the DB snapshot
            pool=cfg.pool,
        )
        return LabIntakeService(
            repo=LabRepository(pool),
            operator=operator,
            bot=bot,
            redis=redis,
            container=container,
            # LAB2b: video intake runs only when the local Bot API server is wired
            # (>20 MB downloads + on-disk paths). Empty base url (dev) → video is
            # refused gracefully in intake_file.
            video_enabled=bool(settings.lab.bot_api_base_url),
        )
