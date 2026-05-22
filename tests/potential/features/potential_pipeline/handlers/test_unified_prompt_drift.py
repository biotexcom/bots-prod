"""S46 — every consumer flow uses the unified generic prompt.

Source-grep walk verifying each LLM flow uses flow_prompt_text_input
from libs.templates.flows and each compound flow / standalone picker uses
FlowPrompts.date_picker() (never per-track emoji variants).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

_BASE = "potential/features/potential_pipeline/handlers"

# ===== LLM prompt_text: must use flow_prompt_text_input =====

_LLM_FLOW_FILES: list[str] = [
    # Track A
    f"{_BASE}/track_a/period_cancel_flow.py",
    f"{_BASE}/track_a/period_reschedule_flow.py",
    f"{_BASE}/track_a/coke_stop_flow.py",
    f"{_BASE}/track_a/coke_extend_flow.py",
    # Track B
    f"{_BASE}/track_b/analyses_cancel_flow.py",
    f"{_BASE}/track_b/analyses_reschedule_flow.py",
    f"{_BASE}/track_b/analyses_result_reschedule_flow.py",
    f"{_BASE}/track_b/verdict_rejected_flow.py",
    f"{_BASE}/track_b/donor_verdict_rejected_flow.py",
    f"{_BASE}/track_b/treatment_cancel_flow.py",
    f"{_BASE}/track_b/verdict_treatment_flow.py",
    # Track C
    f"{_BASE}/track_c/other_text_flow.py",
    f"{_BASE}/track_c/other_cancel_flow.py",
    f"{_BASE}/track_c/other_reschedule_picker.py",
    # Track D
    f"{_BASE}/track_d/dif_skip_flow.py",
    f"{_BASE}/track_d/dif_reschedule_flow.py",
    f"{_BASE}/track_d/flight_reschedule_flow.py",
    f"{_BASE}/track_d/not_flown_flow.py",
    # Non-track
    f"{_BASE}/archive/archive_flow.py",
    f"{_BASE}/callback/return_flow.py",
    f"{_BASE}/finale/not_joined_flow.py",
]


@pytest.mark.parametrize("path", _LLM_FLOW_FILES)
def test_llm_flow_uses_generic_prompt(path: str) -> None:
    text = Path(path).read_text()
    assert "prompt_text=flow_prompt_text_input" in text, (
        f"{path} does not use flow_prompt_text_input as prompt_text"
    )


@pytest.mark.parametrize("path", _LLM_FLOW_FILES)
def test_llm_flow_no_per_track_prompt(path: str) -> None:
    text = Path(path).read_text()
    assert not re.search(
        r"prompt_text=flow_prompt_(?!text_input)\w+",
        text,
    ), f"{path} still uses a per-track prompt function"


_ALLOWED_LOCAL_PROMPTS = {
    f"{_BASE}/track_b/treatment_prolong_flow.py": {"_prolong_prompt"},
    f"{_BASE}/track_b/verdict_treatment_flow.py": {"_treatment_dynamic_prompt"},
}


@pytest.mark.parametrize("path", _LLM_FLOW_FILES)
def test_flow_has_no_local_prompt_def(path: str) -> None:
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


# ===== Date prompts: no per-track variants anywhere =====

_ALL_HANDLER_FILES: list[str] = [
    *_LLM_FLOW_FILES,
    # Compound flows with show_stage2_calendar
    f"{_BASE}/track_b/treatment_prolong_flow.py",
    # Standalone date pickers
    f"{_BASE}/track_a/period_started_picker.py",
    f"{_BASE}/track_a/period_waiting_picker.py",
    f"{_BASE}/track_a/coke_start_picker.py",
    f"{_BASE}/track_a/coke_finish_picker.py",
    f"{_BASE}/track_b/analyses_picker.py",
    f"{_BASE}/track_b/analyses_submit.py",
    f"{_BASE}/track_b/doctor_1st_entry_picker.py",
    f"{_BASE}/track_b/doctor_2nd_entry_picker.py",
    f"{_BASE}/track_b/donor_verdict_ok.py",
    f"{_BASE}/track_b/treatment_done_picker.py",
    f"{_BASE}/track_b/verdict_ok.py",
    f"{_BASE}/track_c/other_complete.py",
    f"{_BASE}/track_d/dif_entry_picker.py",
    f"{_BASE}/track_d/dif_ok_picker.py",
    f"{_BASE}/track_d/flight_entry_picker.py",
    f"{_BASE}/track_d/fly_ok_picker.py",
    f"{_BASE}/finale/joined_handler.py",
]


@pytest.mark.parametrize("path", _ALL_HANDLER_FILES)
def test_no_per_track_date_picker(path: str) -> None:
    text = Path(path).read_text()
    assert not re.search(
        r"FlowPrompts\.date_picker_\w+\(\)",
        text,
    ), f"{path} still uses a per-track date_picker method"


@pytest.mark.parametrize("path", _ALL_HANDLER_FILES)
def test_no_date_prompt_kwarg(path: str) -> None:
    text = Path(path).read_text()
    assert "date_prompt=" not in text, (
        f"{path} still passes date_prompt= to show_stage2_calendar"
    )
