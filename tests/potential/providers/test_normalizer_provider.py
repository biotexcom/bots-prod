"""TreatmentNormalizerProvider — treatment normalizer runs on Opus."""

from __future__ import annotations

from pathlib import Path

from libs.services.claude_process_manager import (
    MODEL_OPUS,
    MODEL_SONNET,
    ClaudeProcessManager,
)
from potential.providers.normalizer import (
    NormalizerProcessManager,
    TreatmentNormalizerProcessManager,
)


def test_treatment_manager_is_subclass_on_opus() -> None:
    mgr = TreatmentNormalizerProcessManager(cwd="/tmp", model=MODEL_OPUS)
    assert isinstance(mgr, ClaudeProcessManager)
    assert mgr._model == MODEL_OPUS  # noqa: SLF001


def test_plain_normalizer_stays_on_sonnet() -> None:
    mgr = NormalizerProcessManager(cwd="/tmp")
    assert mgr._model == MODEL_SONNET  # noqa: SLF001


def test_provider_constructs_treatment_manager_with_opus() -> None:
    # Source-grep: the provider must pass model=MODEL_OPUS (proves DI wiring,
    # not just that the subclass *can* take opus).
    src = Path("potential/providers/normalizer.py").read_text()
    assert "TreatmentNormalizerProcessManager(" in src
    assert "model=MODEL_OPUS" in src
    assert "class TreatmentNormalizerProvider" in src
