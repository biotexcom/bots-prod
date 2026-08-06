"""№9 (a)(b): the reply ANCHOR belongs to the code, not to the brain.

Owner (queue §9, «почему реплай не делает — он должен»): anchoring is MECHANICS.
Where the outgoing message was CAUSED by a known source message, the code sets
`reply_parameters` from it; the brain's `[[REPLY:#id]]` stays valid as an
OVERRIDE, never as the only channel — an invented id must cost a warning, not
the anchor.
"""

from __future__ import annotations

import structlog.testing
from aiogram.types import ReplyParameters

from libs.flows.group_confirm import reply_marker_params


def test_a_turn_with_no_marker_anchors_to_the_subject() -> None:
    params = reply_marker_params(None, frozenset({777}), {}, default_reply_to=777)

    assert params == ReplyParameters(message_id=777, allow_sending_without_reply=True)


def test_a_valid_marker_still_overrides_the_default() -> None:
    params = reply_marker_params(555, frozenset({555, 777}), {}, default_reply_to=777)

    assert params is not None
    assert params.message_id == 555


def test_an_invalid_marker_warns_and_falls_back_to_the_default() -> None:
    """A fabricated id costs the WARNING it always cost — but not the anchor."""
    with structlog.testing.capture_logs() as logs:
        params = reply_marker_params(
            999, frozenset({777}), {"send_id": 1}, default_reply_to=777
        )

    assert params is not None
    assert params.message_id == 777
    assert any(e["event"] == "brain_dialog_reply_rejected" for e in logs)


def test_no_marker_and_no_default_still_anchors_nothing() -> None:
    assert reply_marker_params(None, frozenset(), {}) is None


def test_a_dm_surface_without_a_seam_is_unchanged() -> None:
    """`default_reply_to` defaults to None, so every caller that does not pass it
    — every DM surface — behaves byte-identically."""
    assert reply_marker_params(None, frozenset({777}), {}) is None
    assert reply_marker_params(777, frozenset({777}), {}) == ReplyParameters(
        message_id=777, allow_sending_without_reply=True
    )
