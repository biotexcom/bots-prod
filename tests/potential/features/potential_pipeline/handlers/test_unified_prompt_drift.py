"""DL-S13-6 — every consumer flow uses `flow_prompt_text_input`.

Source-grep walk over the 12 flow files. After this lands, adding a new
flow that defines its own `_prompt(...)` will fail this test.

The two PreconfirmTextInputFlow consumers (archive_flow, return_flow) keep
their `_prompt_with_suggestions` helper for the step-0 chooser keyboard
prompt — that's a different surface from the text-input fallback.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

_FLOW_FILES = [
    "potential/features/potential_pipeline/handlers/track_a/period_cancel_flow.py",
    "potential/features/potential_pipeline/handlers/track_a/coke_stop_flow.py",
    "potential/features/potential_pipeline/handlers/track_b/analyses_cancel_flow.py",
    "potential/features/potential_pipeline/handlers/track_b/verdict_rejected_flow.py",
    "potential/features/potential_pipeline/handlers/track_b/treatment_cancel_flow.py",
    "potential/features/potential_pipeline/handlers/track_b/verdict_treatment_flow.py",
    "potential/features/potential_pipeline/handlers/track_b/treatment_prolong_flow.py",
    "potential/features/potential_pipeline/handlers/track_c/other_text_flow.py",
    "potential/features/potential_pipeline/handlers/track_c/other_cancel_flow.py",
    "potential/features/potential_pipeline/handlers/finale/not_joined_flow.py",
    "potential/features/potential_pipeline/handlers/archive/archive_flow.py",
    "potential/features/potential_pipeline/handlers/callback/return_flow.py",
]


@pytest.mark.parametrize("path", _FLOW_FILES)
def test_flow_imports_flow_prompt_text_input(path: str) -> None:
    text = Path(path).read_text()
    # Allow either single-name or multi-name import from libs.templates.flows
    # (e.g. return_flow also imports `FlowPrompts` for the no-suggestion
    # fallback path — see /pr-review I1).
    pattern = re.compile(
        r"from libs\.templates\.flows import [^\n]*\bflow_prompt_text_input\b"
    )
    assert pattern.search(text) is not None, (
        f"{path} missing import of flow_prompt_text_input"
    )
    assert "prompt_text=flow_prompt_text_input" in text, (
        f"{path} does not pass flow_prompt_text_input as prompt_text"
    )


@pytest.mark.parametrize("path", _FLOW_FILES)
def test_flow_has_no_local_prompt_def(path: str) -> None:
    """No `async def _prompt(...)` — replaced by the unified helper.

    `_prompt_with_suggestions` (preconfirm step-0) and `_prompt_text` (other
    auxiliary helpers) are allowed; only `_prompt` is the regression we
    care about.
    """
    text = Path(path).read_text()
    assert re.search(r"\nasync def _prompt\(", text) is None, (
        f"{path} still defines local async def _prompt(...) function"
    )
    assert re.search(r"\nasync def _text_prompt\(", text) is None, (
        f"{path} still defines local async def _text_prompt(...) function"
    )
