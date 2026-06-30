"""Phase S39/S50 — merge format test for treatment verdict flow.

Verifies the handler checks treatment active + full_ru and passes existing_text
to CLI normalization, and that text_input_cli builds the merge prompt.
"""

from __future__ import annotations

from pathlib import Path


def test_merge_guard_checks_treatment_active_and_full_ru() -> None:
    """Handler must check BOTH treatment.kind==ACTIVE AND treatment.full_ru."""
    src = Path(
        "apps/potential/features/potential_pipeline/handlers/track_b/verdict_treatment_flow.py",
    ).read_text()
    stage1 = src[src.index("async def stage1_input(") :]
    stage1 = stage1[: stage1.index("await start_cli_normalization")]
    assert "TrackBStageKind.ACTIVE" in stage1
    assert "merge_card.treatment.full_ru" in stage1


def test_merge_passes_existing_text_to_cli() -> None:
    """Handler must pass existing_text to start_cli_normalization."""
    src = Path(
        "apps/potential/features/potential_pipeline/handlers/track_b/verdict_treatment_flow.py",
    ).read_text()
    stage1 = src[src.index("async def stage1_input(") :]
    assert "existing_text=existing_text" in stage1


def test_cli_module_contains_merge_prompt_format() -> None:
    """text_input_cli must build the prompt with English action/existing/input
    markers (smart-normalizer Part A — design §4.1)."""
    src = Path("apps/potential/flows/text_input_cli.py").read_text()
    assert 'f"ACTION: {action}"' in src
    assert "CURRENT TREATMENT:" in src
    assert "INPUT:" in src
