"""Drift-lock: the treatment manager is injected ONLY in the two treatment
flows; all other flows keep NormalizerProcessManager. Source-grep, not DI
introspection. (Model is Sonnet 5 since fix-2b §4.1 — this test is
model-agnostic: it greps the manager CLASS name, not the model.)"""

from __future__ import annotations

from pathlib import Path

_FLOWS_DIR = Path("apps/potential/features/potential_pipeline/handlers")
_TREATMENT_MANAGER_TYPE = "TreatmentNormalizerProcessManager"
_TREATMENT_FILES = {
    "track_b/verdict_treatment_flow.py",
    "track_b/treatment_prolong_flow.py",
}


def test_only_treatment_flows_inject_opus_manager() -> None:
    # Match the INJECTION pattern, not the bare type name: the cancel-kill
    # middleware in handlers/__init__.py legitimately references the type to
    # list which managers to stop — that is wiring, not a flow injection.
    inject = f"FromDishka[{_TREATMENT_MANAGER_TYPE}]"
    offenders: list[str] = []
    for path in _FLOWS_DIR.rglob("*.py"):
        rel = path.relative_to(_FLOWS_DIR).as_posix()
        if inject in path.read_text() and rel not in _TREATMENT_FILES:
            offenders.append(rel)
    assert offenders == [], f"Opus manager leaked into non-treatment flows: {offenders}"


def test_both_treatment_flows_inject_opus_manager() -> None:
    for rel in _TREATMENT_FILES:
        src = (_FLOWS_DIR / rel).read_text()
        assert _TREATMENT_MANAGER_TYPE in src, (
            f"{rel} must inject {_TREATMENT_MANAGER_TYPE}"
        )
        # The two CLI entry points both consume the manager.
        assert src.count(f"FromDishka[{_TREATMENT_MANAGER_TYPE}]") == 2, (
            f"{rel} must inject {_TREATMENT_MANAGER_TYPE} in both stage1 handlers"
        )


def test_treatment_flows_do_not_use_plain_normalizer() -> None:
    for rel in _TREATMENT_FILES:
        src = (_FLOWS_DIR / rel).read_text()
        assert "FromDishka[NormalizerProcessManager]" not in src
