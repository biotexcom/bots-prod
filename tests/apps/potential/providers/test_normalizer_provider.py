"""TreatmentNormalizerProvider — treatment normalizer runs on Sonnet 5."""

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


def test_both_providers_wire_sonnet() -> None:
    # All normalization runs on Sonnet 5 (fix-2b §4.1, owner 2026-07-07; QA alone
    # stays Opus). The model choice lives in build_normalizer_config; assert (a)
    # the builder pins model=MODEL_SONNET and (b) BOTH providers construct via it
    # under the two conduit surfaces.
    builder_src = Path("libs/llm/engine/normalizer_surface.py").read_text()
    assert "def build_normalizer_config(" in builder_src
    assert "model=MODEL_SONNET" in builder_src
    assert "model=MODEL_OPUS" not in builder_src  # no surface here regressed to Opus

    prov_src = Path("apps/potential/providers/normalizer.py").read_text()
    assert prov_src.count("build_normalizer_config(") == 2
    assert "class NormalizerProvider" in prov_src
    assert "class TreatmentNormalizerProvider" in prov_src
    assert "Surface.MANAGER_ANALYSES" in prov_src
    assert "Surface.TREATMENT" in prov_src
