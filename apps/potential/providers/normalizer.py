from __future__ import annotations

from collections.abc import AsyncIterator

import redis.asyncio as redis
from dishka import Provider, Scope, provide

from libs.core.config import Settings
from libs.llm.capture.recorder import DialogRecorder
from libs.llm.engine.claude_pool import ClaudePool
from libs.llm.engine.claude_process_manager import ClaudeProcessManager
from libs.llm.engine.normalizer_surface import (
    SURFACES,
    build_normalizer_config,
    register_surface,
)
from libs.llm.engine.redis_session_store import RedisSessionStore
from libs.llm.hooks.claim_guard import CandidateCoverageCheck, ClaimGuard
from libs.models.enums import Surface


class NormalizerProcessManager(ClaudeProcessManager):
    """Regular normalizer — every flow except the two treatment flows. Wired to
    the model in `build_normalizer_config` by NormalizerProvider — Sonnet 5 since
    fix-2b §4.1 (owner 2026-07-07); QA alone stays on Opus."""

    __slots__ = ()


class TreatmentNormalizerProcessManager(ClaudeProcessManager):
    """Treatment normalizer — verdict_treatment + treatment_prolong only.

    Identical wiring to NormalizerProcessManager (same cwd / rules / prompt /
    model — Sonnet 5 since fix-2b §4.1). The class exists as
    a separate Dishka DI key so the treatment flows resolve their own APP-scope
    manager and NormalizerKillMiddleware can enumerate both manager types.
    """

    __slots__ = ()


class NormalizerProvider(Provider):
    scope = Scope.APP

    @provide
    async def normalizer_process_manager(
        self,
        settings: Settings,
        r: redis.Redis,
        claude_pool: ClaudePool,
        recorder: DialogRecorder,
    ) -> AsyncIterator[NormalizerProcessManager]:
        # Unified onto SurfaceConfig (conduit-1b): the manager brain now lives in
        # the SURFACES registry like lab-operator. Behaviour-identical — the
        # builder reproduces every config arg (model, DENY_ALL_FS, tools="",
        # "norm" memory, pool == DEFAULT_POOL). Since vision-speed §4.10 the
        # turn ceiling and the resume policy ride the config too — this surface
        # gets 10 turns and `fail_and_clear`; TREATMENT keeps the defaults.
        cfg = build_normalizer_config(
            surface=Surface.MANAGER_ANALYSES,
            brain_dir=settings.potential_normalizer_project_path,
            claude_pool=claude_pool,
            common=(
                str(settings.ai_root / "common/rules/conductor.md"),
                str(settings.ai_root / "common/rules/dialog-output.md"),
                # ф1 §4.23-B1: the Uzbek-Latin script rule — ONE home, every surface
                # that writes Uzbek includes it (the manager may work in Uzbek).
                str(settings.ai_root / "common/rules/uzbek-latin.md"),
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
            recorder=recorder,
            surface=Surface.MANAGER_ANALYSES,
            # vision-speed §4.10: the turn ceiling and the resume policy are
            # SURFACE data — the config decides, the provider only forwards.
            max_turns=cfg.max_turns,
            resume_fallback=cfg.resume_fallback,
            # lab-one §4.21 (case C39): every candidate `search_identity`
            # returns must be COVERED before the turn ends — linked, or
            # answered about. The live failure was candidate #4 vanishing with
            # no event and no word; this makes that impossible to repeat
            # silently. TreatmentNormalizerProvider below is a DIFFERENT
            # surface with no identity tools — deliberately not given hooks.
            hooks=producer_identity_guard().hooks(),
        )
        yield mgr
        await mgr.stop_all()


def producer_identity_guard() -> ClaimGuard:
    """The producer's identity seatbelt (lab-one §4.21).

    One check only: no candidate the search returned may be left without a
    word or an identity event. The retry reason names the ids, so the brain
    is told exactly what it dropped rather than asked to guess."""
    return ClaimGuard(
        (),
        surface="producer",
        candidate_coverage=CandidateCoverageCheck(
            retry_reason=(
                "search_identity returned {count} candidates; {ids} were left"
                " without a word and without an identity event. Present them to"
                " the manager, or record her answer for each — every candidate"
                " gets one or the other before you finish."
            ),
        ),
    )


class TreatmentNormalizerProvider(Provider):
    scope = Scope.APP

    @provide
    async def treatment_normalizer_process_manager(
        self,
        settings: Settings,
        r: redis.Redis,
        claude_pool: ClaudePool,
        recorder: DialogRecorder,
    ) -> AsyncIterator[TreatmentNormalizerProcessManager]:
        cfg = build_normalizer_config(
            surface=Surface.TREATMENT,
            brain_dir=settings.potential_normalizer_project_path,
            claude_pool=claude_pool,
            common=(
                str(settings.ai_root / "common/rules/conductor.md"),
                str(settings.ai_root / "common/rules/dialog-output.md"),
                str(settings.ai_root / "common/rules/uzbek-latin.md"),  # ф1 §4.23-B1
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
            recorder=recorder,
            surface=Surface.TREATMENT,
            # vision-speed §4.10: the turn ceiling and the resume policy are
            # SURFACE data — the config decides, the provider only forwards.
            max_turns=cfg.max_turns,
            resume_fallback=cfg.resume_fallback,
            # lab-one §4.21 (case C39): every candidate `search_identity`
            # returns must be COVERED before the turn ends — linked, or
            # answered about. The live failure was candidate #4 vanishing with
            # no event and no word; this makes that impossible to repeat
            # silently. TreatmentNormalizerProvider below is a DIFFERENT
            # surface with no identity tools — deliberately not given hooks.
            hooks=producer_identity_guard().hooks(),
        )
        yield mgr
        await mgr.stop_all()
