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
    # All normalization runs on Opus 4.8 (design §2.7): BOTH providers must
    # construct their manager with model=MODEL_OPUS (proves DI wiring).
    src = Path("apps/potential/providers/normalizer.py").read_text()
    assert "TreatmentNormalizerProcessManager(" in src
    assert "class TreatmentNormalizerProvider" in src
    assert "class NormalizerProvider" in src
    assert src.count("model=MODEL_OPUS") == 2
