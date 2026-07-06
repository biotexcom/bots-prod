from __future__ import annotations

from collections.abc import AsyncIterator

import redis.asyncio as redis
from dishka import Provider, Scope, provide

from libs.core.config import Settings
from libs.llm.engine.claude_pool import ClaudePool
from libs.llm.engine.claude_process_manager import ClaudeProcessManager
from libs.llm.engine.normalizer_surface import (
    SURFACES,
    build_normalizer_config,
    register_surface,
)
from libs.llm.engine.redis_session_store import RedisSessionStore
from libs.models.enums import Surface


class NormalizerProcessManager(ClaudeProcessManager):
    """Regular normalizer — every flow except the two treatment flows. Wired on
    Opus 4.8 by NormalizerProvider (2026-06-09 claude-cli-rework design §2.7:
    all normalization on Opus)."""

    __slots__ = ()


class TreatmentNormalizerProcessManager(ClaudeProcessManager):
    """Treatment normalizer — verdict_treatment + treatment_prolong only.

    Identical wiring to NormalizerProcessManager (same cwd / rules / prompt /
    Opus model since the 2026-06-09 design §2.7 moved everything to Opus). The
    class exists as
    a separate Dishka DI key so the treatment flows resolve their own APP-scope
    manager and NormalizerKillMiddleware can enumerate both manager types.
    """

    __slots__ = ()


class NormalizerProvider(Provider):
    scope = Scope.APP

    @provide
    async def normalizer_process_manager(
        self, settings: Settings, r: redis.Redis, claude_pool: ClaudePool
    ) -> AsyncIterator[NormalizerProcessManager]:
        # Unified onto SurfaceConfig (conduit-1b): the manager brain now lives in
        # the SURFACES registry like lab-operator. Behaviour-identical — the
        # builder reproduces every config arg (Opus, DENY_ALL_FS, tools="",
        # "norm" memory, pool == DEFAULT_POOL); max_turns stays the manager's own
        # default of 3 (neither path passes it).
        cfg = build_normalizer_config(
            surface=Surface.MANAGER_ANALYSES,
            brain_dir=settings.potential_normalizer_project_path,
            claude_pool=claude_pool,
            common=(
                str(settings.ai_root / "common/rules/conductor.md"),
                str(settings.ai_root / "common/rules/dialog-output.md"),
                # passport forgery check — analyses surface reads passports; the
                # treatment surface deliberately does NOT include it (no passports).
                str(settings.ai_root / "common/rules/passport-authenticity.md"),
                # humane refusal relay — cross-surface (lab/doctor add it later).
                str(settings.ai_root / "common/rules/refusal-tone.md"),
            ),
        )
        if cfg.surface not in SURFACES:
            register_surface(cfg)
        assert cfg.memory_namespace is not None  # normalizer surface always has memory
        mgr = NormalizerProcessManager(
            cwd=cfg.brain_dir,
            brain_dir=cfg.brain_dir,
            disallowed_tools=cfg.disallowed_tools,
            tools=cfg.tools,
            model=cfg.model,
            pool=cfg.pool,
            common=cfg.common,
            session_store=RedisSessionStore(r, surface=cfg.memory_namespace),
        )
        yield mgr
        await mgr.stop_all()


class TreatmentNormalizerProvider(Provider):
    scope = Scope.APP

    @provide
    async def treatment_normalizer_process_manager(
        self, settings: Settings, r: redis.Redis, claude_pool: ClaudePool
    ) -> AsyncIterator[TreatmentNormalizerProcessManager]:
        cfg = build_normalizer_config(
            surface=Surface.TREATMENT,
            brain_dir=settings.potential_normalizer_project_path,
            claude_pool=claude_pool,
            common=(
                str(settings.ai_root / "common/rules/conductor.md"),
                str(settings.ai_root / "common/rules/dialog-output.md"),
            ),
        )
        if cfg.surface not in SURFACES:
            register_surface(cfg)
        assert cfg.memory_namespace is not None  # normalizer surface always has memory
        mgr = TreatmentNormalizerProcessManager(
            cwd=cfg.brain_dir,
            brain_dir=cfg.brain_dir,
            disallowed_tools=cfg.disallowed_tools,
            tools=cfg.tools,
            model=cfg.model,
            pool=cfg.pool,
            common=cfg.common,
            session_store=RedisSessionStore(r, surface=cfg.memory_namespace),
        )
        yield mgr
        await mgr.stop_all()
