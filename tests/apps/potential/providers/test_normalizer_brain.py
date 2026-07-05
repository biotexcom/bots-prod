from pathlib import Path
from unittest.mock import MagicMock

import pytest
import redis.asyncio as redis
from dishka import make_async_container

from apps.potential.providers.normalizer import (
    NormalizerProcessManager,
    NormalizerProvider,
    TreatmentNormalizerProcessManager,
    TreatmentNormalizerProvider,
)
from libs.core.config import Settings, get_settings
from libs.llm.engine.claude_pool import DEFAULT_POOL
from libs.llm.engine.claude_process_manager import (
    DENY_ALL_FS,
    MODEL_OPUS,
    _read_brain,
)
from libs.providers.claude_pools import ClaudePoolProvider


def test_normalizer_brain_assembles_from_ai_tree() -> None:
    get_settings.cache_clear()
    s = get_settings()
    assembled = _read_brain(s.potential_normalizer_project_path, ())
    assert assembled.lstrip().startswith("#")  # the brain's H1 role header
    assert "1-formatting" not in assembled  # content, not filenames


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Settings:
    # Both providers read the brain at construction (brain-flip), so the path
    # must point at a real brain dir with a CLAUDE.md.
    brain = tmp_path / "potential-normalizer"
    brain.mkdir()
    (brain / "CLAUDE.md").write_text("# Role\nnormalizer", encoding="utf-8")
    monkeypatch.setenv("BOT_TOKEN", "x")
    monkeypatch.setenv("DATABASE_URL", "postgresql://x/x")
    monkeypatch.setenv("POTENTIAL_NORMALIZER_PROJECT_PATH", str(brain))
    return Settings()


@pytest.mark.asyncio
async def test_normalizer_provider_injects_brain_and_deny_list(
    settings: Settings,
) -> None:
    # Resolving THROUGH the provider catches a regression that drops brain_dir
    # (leaving the manager in legacy cwd-loading mode) — the helper test cannot.
    container = make_async_container(
        ClaudePoolProvider(),
        NormalizerProvider(),
        context={Settings: settings, redis.Redis: MagicMock(spec=redis.Redis)},
    )
    mgr = await container.get(NormalizerProcessManager)
    assert mgr._system_prompt is not None  # brain injected, not legacy
    assert mgr._disallowed == DENY_ALL_FS
    # Behaviour-neutrality guard (§2.7): the provider must FORWARD cfg.model /
    # cfg.pool / cfg.tools into the manager. The manager's class default is
    # Sonnet + DEFAULT_POOL is a singleton, so a dropped forwarding would
    # silently downgrade the model / split the pool with the grep still green.
    assert mgr._model == MODEL_OPUS
    assert mgr._pool is DEFAULT_POOL
    assert mgr._tools == ""
    from libs.llm.engine.normalizer_surface import SURFACES
    from libs.models.enums import Surface

    assert Surface.MANAGER_ANALYSES in SURFACES  # unification: registered on resolve
    await container.close()


@pytest.mark.asyncio
async def test_treatment_normalizer_provider_injects_brain_and_deny_list(
    settings: Settings,
) -> None:
    container = make_async_container(
        ClaudePoolProvider(),
        TreatmentNormalizerProvider(),
        context={Settings: settings, redis.Redis: MagicMock(spec=redis.Redis)},
    )
    mgr = await container.get(TreatmentNormalizerProcessManager)
    assert mgr._system_prompt is not None
    assert mgr._disallowed == DENY_ALL_FS
    # Same behaviour-neutrality guard as the regular normalizer (§2.7).
    assert mgr._model == MODEL_OPUS
    assert mgr._pool is DEFAULT_POOL
    assert mgr._tools == ""
    from libs.llm.engine.normalizer_surface import SURFACES
    from libs.models.enums import Surface

    assert Surface.TREATMENT in SURFACES
    await container.close()


@pytest.mark.asyncio
async def test_both_providers_attach_conductor_and_dialog_output(
    settings: Settings,
) -> None:
    """1c §4.11: BOTH manager surfaces load the shared conductor +
    dialog-output fragments — pinned on the RESOLVED manager (the 1b lesson:
    a dropped ctor `common=` forward is invisible to config-level greps)."""
    for provider, key in (
        (NormalizerProvider(), NormalizerProcessManager),
        (TreatmentNormalizerProvider(), TreatmentNormalizerProcessManager),
    ):
        container = make_async_container(
            ClaudePoolProvider(),
            provider,
            context={Settings: settings, redis.Redis: MagicMock(spec=redis.Redis)},
        )
        mgr = await container.get(key)
        assert mgr._system_prompt is not None
        assert "conductor, not a button translator" in mgr._system_prompt
        assert "[[CONFIRM]]" in mgr._system_prompt  # dialog-output contract
        assert "[[TOAST:" in mgr._system_prompt  # the instant-✅-toast line
        await container.close()


def test_producer_rules_carry_1d_contracts() -> None:
    # 1d Task 23: D5b conduct + fact-sheet + FACTS duty + identity
    # confrontation + unread-first — pinned on the rules FILE the manager
    # loads (8-producer.md rides the brain bundle).
    from pathlib import Path

    text = Path(
        "ai/surfaces/potential-normalizer/.claude/rules/8-producer.md"
    ).read_text(encoding="utf-8")
    for needle in (
        "reschedule_send",
        "close_send",
        "deliver_to_topic",
        "mark_messages_seen",
        "record_identity_pending",
        "[[FACTS:",
        "[[PHOTO:",
        "fact-sheet",
    ):
        assert needle in text, needle
