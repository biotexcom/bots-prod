"""TreatmentNormalizerProvider — treatment normalizer runs on Opus."""

from __future__ import annotations

from pathlib import Path

from apps.potential.providers.normalizer import (
    NormalizerProcessManager,
    TreatmentNormalizerProcessManager,
)
from libs.llm.engine.claude_process_manager import (
    MODEL_OPUS,
    MODEL_SONNET,
    ClaudeProcessManager,
)


def test_treatment_manager_is_subclass_on_opus() -> None:
    mgr = TreatmentNormalizerProcessManager(cwd="/tmp", model=MODEL_OPUS)
    assert isinstance(mgr, ClaudeProcessManager)
    assert mgr._model == MODEL_OPUS


def test_bare_normalizer_class_default_is_sonnet() -> None:
    # The base class default stays sonnet; the PROVIDER overrides to Opus below.
    mgr = NormalizerProcessManager(cwd="/tmp")
    assert mgr._model == MODEL_SONNET


def test_regular_normalizer_can_run_opus() -> None:
    mgr = NormalizerProcessManager(cwd="/tmp", model=MODEL_OPUS)
    assert mgr._model == MODEL_OPUS


def test_both_providers_wire_opus() -> None:
    # All normalization runs on Opus 4.8 (design §2.7). After the SurfaceConfig
    # unification the Opus choice lives in build_normalizer_config; assert (a) the
    # builder pins model=MODEL_OPUS and (b) BOTH providers construct via it under
    # the two conduit surfaces — so "all normalization on Opus" cannot silently
    # regress and both surfaces are registered.
    builder_src = Path("libs/llm/engine/normalizer_surface.py").read_text()
    assert "def build_normalizer_config(" in builder_src
    assert "model=MODEL_OPUS" in builder_src

    prov_src = Path("apps/potential/providers/normalizer.py").read_text()
    assert prov_src.count("build_normalizer_config(") == 2
    assert "class NormalizerProvider" in prov_src
    assert "class TreatmentNormalizerProvider" in prov_src
    assert "Surface.MANAGER_ANALYSES" in prov_src
    assert "Surface.TREATMENT" in prov_src
