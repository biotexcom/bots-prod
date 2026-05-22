"""S43 — every consumer flow uses its per-track emoji prompt.

Source-grep walk verifying each LLM flow uses the correct prompt function
from libs.templates.flows and each compound flow passes date_prompt to
show_stage2_calendar.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

_BASE = "potential/features/potential_pipeline/handlers"

# ===== LLM prompt_text mapping =====
# (file_path, expected_prompt_function_name)

_LLM_FLOW_PROMPTS: list[tuple[str, str]] = [
    # Track A
    (f"{_BASE}/track_a/period_cancel_flow.py", "flow_prompt_period"),
    (f"{_BASE}/track_a/period_reschedule_flow.py", "flow_prompt_period"),
    (f"{_BASE}/track_a/coke_stop_flow.py", "flow_prompt_coke"),
    (f"{_BASE}/track_a/coke_extend_flow.py", "flow_prompt_coke"),
    # Track B
    (f"{_BASE}/track_b/analyses_cancel_flow.py", "flow_prompt_analyses"),
    (f"{_BASE}/track_b/analyses_reschedule_flow.py", "flow_prompt_analyses"),
    (f"{_BASE}/track_b/verdict_rejected_flow.py", "flow_prompt_doctor_rejected"),
    (f"{_BASE}/track_b/donor_verdict_rejected_flow.py", "flow_prompt_doctor_rejected"),
    (f"{_BASE}/track_b/treatment_cancel_flow.py", "flow_prompt_treatment"),
    (f"{_BASE}/track_b/verdict_treatment_flow.py", "flow_prompt_treatment"),
    # Track C
    (f"{_BASE}/track_c/other_text_flow.py", "flow_prompt_other"),
    (f"{_BASE}/track_c/other_cancel_flow.py", "flow_prompt_other"),
    (f"{_BASE}/track_c/other_reschedule_picker.py", "flow_prompt_other"),
    # Track D
    (f"{_BASE}/track_d/dif_skip_flow.py", "flow_prompt_dif"),
    (f"{_BASE}/track_d/dif_reschedule_flow.py", "flow_prompt_dif"),
    (f"{_BASE}/track_d/flight_reschedule_flow.py", "flow_prompt_flight"),
    (f"{_BASE}/track_d/not_flown_flow.py", "flow_prompt_flight"),
    # Non-track
    (f"{_BASE}/archive/archive_flow.py", "flow_prompt_archive"),
    (f"{_BASE}/callback/return_flow.py", "flow_prompt_return_queue"),
    (f"{_BASE}/finale/not_joined_flow.py", "flow_prompt_flight"),
]


@pytest.mark.parametrize("path,expected_fn", _LLM_FLOW_PROMPTS)
def test_llm_flow_uses_per_track_prompt(path: str, expected_fn: str) -> None:
    text = Path(path).read_text()
    pattern = re.compile(
        rf"from libs\.templates\.flows import [^\n]*\b{expected_fn}\b",
    )
    assert pattern.search(text) is not None, f"{path} missing import of {expected_fn}"
    assert f"prompt_text={expected_fn}" in text, (
        f"{path} does not pass {expected_fn} as prompt_text"
    )


@pytest.mark.parametrize("path,expected_fn", _LLM_FLOW_PROMPTS)
def test_llm_flow_no_generic_prompt(path: str, expected_fn: str) -> None:
    _ = expected_fn
    text = Path(path).read_text()
    assert "prompt_text=flow_prompt_text_input" not in text, (
        f"{path} still uses generic flow_prompt_text_input"
    )


_ALLOWED_LOCAL_PROMPTS = {
    f"{_BASE}/track_b/treatment_prolong_flow.py": {"_prolong_prompt"},
    f"{_BASE}/track_b/verdict_treatment_flow.py": {"_treatment_dynamic_prompt"},
}


@pytest.mark.parametrize("path,_fn", _LLM_FLOW_PROMPTS)
def test_flow_has_no_local_prompt_def(path: str, _fn: str) -> None:
    text = Path(path).read_text()
    allowed = _ALLOWED_LOCAL_PROMPTS.get(path, set())
    if "_prompt" not in allowed:
        assert re.search(r"\nasync def _prompt\(", text) is None, (
            f"{path} still defines local async def _prompt(...)"
        )
    if "_text_prompt" not in allowed:
        assert re.search(r"\nasync def _text_prompt\(", text) is None, (
            f"{path} still defines local async def _text_prompt(...)"
        )


# ===== Calendar date_prompt drift for compound flows =====

_COMPOUND_FLOWS_WITH_DATE_PROMPT: list[tuple[str, str]] = [
    # Track A
    (f"{_BASE}/track_a/period_cancel_flow.py", "date_picker_period"),
    (f"{_BASE}/track_a/period_reschedule_flow.py", "date_picker_period"),
    (f"{_BASE}/track_a/coke_stop_flow.py", "date_picker_coke"),
    # Track B
    (f"{_BASE}/track_b/analyses_cancel_flow.py", "date_picker_analyses"),
    (f"{_BASE}/track_b/verdict_rejected_flow.py", "date_picker_doctor_rejected"),
    (f"{_BASE}/track_b/donor_verdict_rejected_flow.py", "date_picker_doctor_rejected"),
    (f"{_BASE}/track_b/treatment_prolong_flow.py", "date_picker_treatment"),
    (f"{_BASE}/track_b/verdict_treatment_flow.py", "date_picker_treatment"),
    # Track C
    (f"{_BASE}/track_c/other_text_flow.py", "date_picker_other"),
    (f"{_BASE}/track_c/other_cancel_flow.py", "date_picker_other"),
    (f"{_BASE}/track_c/other_reschedule_picker.py", "date_picker_other"),
    # Track D
    (f"{_BASE}/track_d/dif_skip_flow.py", "date_picker_dif"),
    (f"{_BASE}/track_d/dif_reschedule_flow.py", "date_picker_dif"),
    (f"{_BASE}/track_d/flight_reschedule_flow.py", "date_picker_flight"),
    (f"{_BASE}/track_d/not_flown_flow.py", "date_picker_flight"),
]


@pytest.mark.parametrize("path,expected_method", _COMPOUND_FLOWS_WITH_DATE_PROMPT)
def test_compound_flow_passes_date_prompt(
    path: str,
    expected_method: str,
) -> None:
    text = Path(path).read_text()
    assert f"date_prompt=FlowPrompts.{expected_method}()" in text, (
        f"{path} missing date_prompt=FlowPrompts.{expected_method}() "
        f"in show_stage2_calendar call"
    )


# ===== Standalone date-picker files (inline FlowPrompts.date_picker_*) =====

_STANDALONE_DATE_PICKERS: list[tuple[str, str]] = [
    # Track A
    (f"{_BASE}/track_a/period_started_picker.py", "date_picker_period"),
    (f"{_BASE}/track_a/period_waiting_picker.py", "date_picker_period"),
    (f"{_BASE}/track_a/coke_start_picker.py", "date_picker_coke"),
    (f"{_BASE}/track_a/coke_finish_picker.py", "date_picker_coke"),
    # Track B
    (f"{_BASE}/track_b/analyses_picker.py", "date_picker_analyses"),
    (f"{_BASE}/track_b/analyses_submit.py", "date_picker_analyses"),
    (f"{_BASE}/track_b/doctor_1st_entry_picker.py", "date_picker_doctor"),
    (f"{_BASE}/track_b/doctor_2nd_entry_picker.py", "date_picker_doctor_2nd"),
    (f"{_BASE}/track_b/donor_verdict_ok.py", "date_picker_doctor_2nd"),
    (f"{_BASE}/track_b/treatment_done_picker.py", "date_picker_treatment"),
    (f"{_BASE}/track_b/verdict_ok.py", "date_picker_doctor"),
    # Track C
    (f"{_BASE}/track_c/other_complete.py", "date_picker_other"),
    # Track D
    (f"{_BASE}/track_d/dif_entry_picker.py", "date_picker_dif"),
    (f"{_BASE}/track_d/dif_ok_picker.py", "date_picker_dif"),
    (f"{_BASE}/track_d/flight_entry_picker.py", "date_picker_flight"),
    (f"{_BASE}/track_d/fly_ok_picker.py", "date_picker_flight"),
    # Finale
    (f"{_BASE}/finale/joined_handler.py", "date_picker_flight"),
]


@pytest.mark.parametrize("path,expected_method", _STANDALONE_DATE_PICKERS)
def test_standalone_picker_uses_per_track_date_prompt(
    path: str,
    expected_method: str,
) -> None:
    text = Path(path).read_text()
    assert f"FlowPrompts.{expected_method}()" in text, (
        f"{path} missing FlowPrompts.{expected_method}()"
    )


@pytest.mark.parametrize("path,expected_method", _STANDALONE_DATE_PICKERS)
def test_standalone_picker_no_generic_date_prompt(
    path: str,
    expected_method: str,
) -> None:
    _ = expected_method
    text = Path(path).read_text()
    assert "FlowPrompts.date_picker()" not in text, (
        f"{path} still uses generic FlowPrompts.date_picker()"
    )
