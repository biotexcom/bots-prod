"""Phase S13 sub-scope F drift-locks: legacy bilingual payload-key cleanup.

DL-S13-1: services don't write legacy `reason_*`/`description_*`/etc. payload keys.
DL-S13-2: handlers don't pass legacy `reason_*`/etc. as kwargs to services.
DL-S13-3: NormalizedResult lost the @deprecated `reason_ru`/`reason_uz` shims.
DL-S13-4: SaveContext lost the `reason_ru`/`reason_uz` @property aliases.
"""

from __future__ import annotations

import dataclasses
import re
from pathlib import Path

import pytest


# Match payload dict-key strings + service kwarg parameter names. We anchor on
# quote characters or `=` to avoid matching identifier substrings inside
# variables / comments.
_LEGACY_KEY_RX = re.compile(
    r"""(?<!\w)["'](?P<key>(reason|description|doctor_note|"""
    r"""doctor_reason|added_description)_(ru|uz))["']\s*:""",
)
_LEGACY_KWARG_RX = re.compile(
    r"""(?<!\w)(?P<kw>(reason|description|doctor_note|"""
    r"""doctor_reason|added_description)_(ru|uz))\s*=""",
)

_SERVICE_FILES = [
    "potential/services/period_service.py",
    "potential/services/analysis_service.py",
    "potential/services/other_service.py",
    "potential/services/finale_service.py",
    "potential/services/archive_service.py",
    "potential/services/callback_service.py",
]


@pytest.mark.parametrize("path", _SERVICE_FILES)
def test_no_legacy_payload_keys_in_services(path: str) -> None:
    """DL-S13-1: services write only canonical short_*/full_* keys."""
    text = Path(path).read_text()
    matches = [m.group("key") for m in _LEGACY_KEY_RX.finditer(text)]
    assert matches == [], (
        f"{path} still contains legacy payload key strings: {matches}"
    )


_HANDLER_FILES = [
    "potential/features/potential_pipeline/handlers/track_a/period_cancel_flow.py",
    "potential/features/potential_pipeline/handlers/track_a/coke_stop_flow.py",
    "potential/features/potential_pipeline/handlers/track_b/analyses_cancel_flow.py",
    "potential/features/potential_pipeline/handlers/track_b/verdict_rejected_flow.py",
    "potential/features/potential_pipeline/handlers/track_b/treatment_cancel_flow.py",
    "potential/features/potential_pipeline/handlers/track_b/verdict_treatment_flow.py",
    "potential/features/potential_pipeline/handlers/track_b/treatment_prolong_flow.py",
    "potential/features/potential_pipeline/handlers/track_b/treatment_prolong_choice.py",
    "potential/features/potential_pipeline/handlers/track_c/other_text_flow.py",
    "potential/features/potential_pipeline/handlers/track_c/other_cancel_flow.py",
    "potential/features/potential_pipeline/handlers/track_c/other_end_date_picker.py",
    "potential/features/potential_pipeline/handlers/finale/not_joined_flow.py",
]


@pytest.mark.parametrize("path", _HANDLER_FILES)
def test_no_legacy_kwargs_to_services_in_handlers(path: str) -> None:
    """DL-S13-2: handlers don't pass legacy `reason_*=`/`description_*=`/etc.

    Excludes archive_flow.py + callback/return_flow.py which still use
    `reason_ru`/`reason_uz` as Suggestion field names + FSM keys (preconfirm
    flow internals — separate from the LLM-text consumer call boundary).
    """
    text = Path(path).read_text()
    matches = [m.group("kw") for m in _LEGACY_KWARG_RX.finditer(text)]
    assert matches == [], (
        f"{path} still contains legacy kwargs at call sites: {matches}"
    )


def test_normalized_result_has_no_reason_aliases() -> None:
    """DL-S13-3: NormalizedResult lost @deprecated reason_ru/uz properties."""
    from potential.models.llm import NormalizedResult

    assert not hasattr(NormalizedResult, "reason_ru")
    assert not hasattr(NormalizedResult, "reason_uz")


def test_save_context_has_no_reason_aliases() -> None:
    """DL-S13-4: SaveContext lost reason_ru/uz @property aliases.

    The reason_*/uz fields were @property forwarders to short_*/uz; after
    sub-scope F they're gone (every consumer reads ctx.short_*).
    """
    from libs.flows.text_input_llm import SaveContext

    field_names = {f.name for f in dataclasses.fields(SaveContext)}
    assert "reason_ru" not in field_names
    assert "reason_uz" not in field_names
    # @property previously synthesized the attribute; verify both ways.
    assert not hasattr(SaveContext, "reason_ru")
    assert not hasattr(SaveContext, "reason_uz")
