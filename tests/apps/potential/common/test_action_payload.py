"""`extend_action_payload` — the ONE home of the ACTION_EXTENDED shape (T12)."""

from __future__ import annotations

import pytest

from apps.potential.common.action_payload import extend_action_payload


def test_the_payload_derives_important_and_merges_extra() -> None:
    payload = extend_action_payload(
        previous_event_id=7,
        full_ru="легла в больницу",
        full_uz="kasalxonaga yotdi",
        extra={"new_end_date": "2026-08-01"},
    )
    assert payload["important"] is True
    assert payload["new_end_date"] == "2026-08-01"
    assert (
        extend_action_payload(previous_event_id=7, full_ru="  ", full_uz="", extra={})[
            "important"
        ]
        is False
    )


def test_the_brain_flag_wins_over_the_legacy_derivation() -> None:
    """fix-6 T5 (F2-33): code could only judge «he typed something». The brain
    now judges MATERIALITY, so an explicit `important` overrides the legacy
    derivation in BOTH directions; `None` keeps the old behaviour for callers
    that have no brain judgment to pass."""
    quiet = extend_action_payload(
        previous_event_id=7,
        full_ru="перенесла на пятницу",
        full_uz="jumaga ko'chirdi",
        extra={},
        important=False,
    )
    assert quiet["important"] is False  # words present, but not material
    loud = extend_action_payload(
        previous_event_id=7, full_ru="", full_uz="", extra={}, important=True
    )
    assert loud["important"] is True  # material even with no reason text
    legacy = extend_action_payload(
        previous_event_id=7, full_ru="слова", full_uz="", extra={}, important=None
    )
    assert legacy["important"] is True  # None → the shipped fallback


def test_extra_cannot_override_a_reserved_key() -> None:
    """Post-work (reviewer fan-out): `**extra` was splatted LAST, so a caller
    passing `important` (or any reserved key) silently overrode the derived
    value — defeating the single-derivation point the module exists for."""
    with pytest.raises(ValueError, match="reserved"):
        extend_action_payload(
            previous_event_id=7,
            full_ru="слова",
            full_uz="so'zlar",
            extra={"important": False},
        )
