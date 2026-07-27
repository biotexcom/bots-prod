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
