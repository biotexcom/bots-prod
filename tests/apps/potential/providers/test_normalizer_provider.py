"""TreatmentNormalizerProvider — every normalizer surface runs on Opus 5
(owner 2026-07-27: Opus 5 everywhere)."""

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
    # Every brain surface runs on Opus 5 (owner 2026-07-27: «везде просто Опус 5»,
    # supersedes fix-2b §4.1 Sonnet). The model choice lives in
    # build_normalizer_config; assert (a) the builder pins model=MODEL_OPUS and
    # (b) BOTH providers construct via it under the two conduit surfaces.
    builder_src = Path("libs/llm/engine/normalizer_surface.py").read_text()
    assert "def build_normalizer_config(" in builder_src
    assert "model=MODEL_OPUS" in builder_src
    assert "model=MODEL_SONNET" not in builder_src  # no surface regressed to Sonnet

    prov_src = Path("apps/potential/providers/normalizer.py").read_text()
    assert prov_src.count("build_normalizer_config(") == 2
    assert "class NormalizerProvider" in prov_src
    assert "class TreatmentNormalizerProvider" in prov_src
    assert "Surface.MANAGER_ANALYSES" in prov_src
    assert "Surface.TREATMENT" in prov_src


# EVERY provider that builds a manager from a SurfaceConfig. A new Claude surface
# adds its provider file here — the drift-lock below then demands it forwards the
# configured model. Keep in sync with `grep -rn "model=cfg.model" apps/ libs/`.
_SURFACE_PROVIDERS: dict[str, int] = {
    "apps/potential/providers/normalizer.py": 2,  # normalizer + treatment
    # lab-one §4.13: apps/lab/providers/intake.py builds NO manager any more
    # — intake reads with the eye and routes in code.
    "apps/lab/providers/dialog.py": 1,  # lab dialog
    "libs/providers/vision.py": 1,  # the Claude vision eye
    "apps/doctor/providers/operator.py": 1,  # ф5 doctor-operator
}


def test_providers_forward_cfg_model_into_the_manager() -> None:
    # DRIFT-LOCK (C11). Before fix-2b the `mgr._model == MODEL_OPUS` pins doubled
    # as a forwarding guard: the class default was sonnet, so a dropped
    # `model=cfg.model` showed up as the wrong model. Now that every surface here
    # IS sonnet, a dropped forward is INVISIBLE — the manager falls back to the
    # identical class default and every model pin stays green. Then the day a
    # surface moves back to Opus, the config change is silently ignored.
    # Pin the forward at the source, at EVERY site.
    for path, expected in _SURFACE_PROVIDERS.items():
        src = Path(path).read_text()
        assert src.count("model=cfg.model") == expected, (
            f"{path} must forward model=cfg.model {expected}× "
            "— a dropped forward silently pins the class default"
        )


def test_surface_provider_inventory_is_complete() -> None:
    # ...and the inventory itself cannot rot: no provider may forward a model
    # without being listed above (else the drift-lock silently skips it, which
    # is exactly how apps/lab/providers/{intake,dialog}.py were first missed).
    # Scoped to the PROJECT provider trees (DI §6: apps/*/providers/ +
    # libs/providers/) — a bare `**/providers/*.py` also walks `.venv`
    # site-packages (openai/providers/, pydantic_settings/.../providers/), making
    # the test hostage to whatever pip installed.
    candidates = [
        *Path("apps").glob("*/providers/*.py"),
        *Path("libs/providers").glob("*.py"),
    ]
    found = {p for p in candidates if "model=cfg.model" in p.read_text()}
    assert {Path(p) for p in _SURFACE_PROVIDERS} == found


def test_the_treatment_manager_carries_no_identity_hooks() -> None:
    """Plan lock (lab-one §4.21 Clarify): «TreatmentNormalizerProvider is a
    different surface — leave it». The guard was once pasted into BOTH
    constructors with a comment claiming the opposite (post-work review find);
    this source lock keeps `hooks=` in the producer manager only."""
    source = Path("apps/potential/providers/normalizer.py").read_text(
        encoding="utf-8"
    )
    treatment_half = source.split("class TreatmentNormalizerProvider")[1]
    assert "hooks=" not in treatment_half
    producer_half = source.split("class TreatmentNormalizerProvider")[0]
    assert producer_half.count("hooks=") == 1
