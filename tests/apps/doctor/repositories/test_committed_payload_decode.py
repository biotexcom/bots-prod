"""fix-4 post-work test-quality: `_committed_from_payload` glyph recovery.

The fix-4 F2-60 backwards-read contract (database.md §20): a VERDICT_COMMITTED
event written BEFORE fix-4 carries neither `has_treatment` nor `has_analyses`,
and both flags are recovered from `glyphs` (🤒 = treatment, 🧪 = analyses).
Mutation analysis showed the fallback ran in repo tests but its OUTPUT was
never asserted — swapping the two glyph probes or dropping the fallback
survived the suite. These examples kill those mutants; explicit keys must
also always win over the glyph string.
"""

from __future__ import annotations

from typing import Any

import pytest

from apps.doctor.repositories.case_repo import _committed_from_payload


def _legacy(glyphs: str) -> dict[str, Any]:
    return {
        "round_no": 1,
        "kind": "approved",
        "text": "т",
        "tail": "",
        "glyphs": glyphs,
    }


@pytest.mark.parametrize(
    ("glyphs", "treatment", "analyses"),
    [
        ("🟢", False, False),
        ("🟢🤒", True, False),
        ("🟢🧪", False, True),
        ("🟢🤒🧪", True, True),
        ("🤒🧪", True, True),
        ("", False, False),
    ],
)
def test_legacy_payload_recovers_both_flags_from_glyphs(
    glyphs: str, treatment: bool, analyses: bool
) -> None:
    cv = _committed_from_payload(_legacy(glyphs))
    assert cv.has_treatment is treatment
    assert cv.has_analyses is analyses


def test_explicit_keys_always_win_over_the_glyph_string() -> None:
    """A fix-4 writer states the flags; the glyphs are display-only then."""
    p = _legacy("🤒🧪") | {"has_treatment": False, "has_analyses": False}
    cv = _committed_from_payload(p)
    assert cv.has_treatment is False
    assert cv.has_analyses is False


def test_explicit_true_needs_no_glyph() -> None:
    p = _legacy("🟢") | {"has_treatment": True, "has_analyses": True}
    cv = _committed_from_payload(p)
    assert cv.has_treatment is True
    assert cv.has_analyses is True
