"""The prod guardrails (plan T18 test 2, queue §15 c1)."""

from __future__ import annotations

import pytest

from tooling.mcp.tg_rooms.guard import (
    FORBIDDEN_PROD_BOT_METHODS,
    ForbiddenProdCall,
    ensure_bot_call_allowed,
)


@pytest.mark.parametrize("method", sorted(FORBIDDEN_PROD_BOT_METHODS))
def test_every_one_way_call_is_refused_on_prod(method: str) -> None:
    with pytest.raises(ForbiddenProdCall, match=method):
        ensure_bot_call_allowed("prod", method)


@pytest.mark.parametrize("method", sorted(FORBIDDEN_PROD_BOT_METHODS))
def test_the_same_calls_stay_available_on_dev(method: str) -> None:
    # The one-time dev logOut is a documented setup step — blocking it there
    # would break the local Bot API server's own instructions.
    ensure_bot_call_allowed("dev", method)


@pytest.mark.parametrize("method", ["createChatInviteLink", "setChatMemberTag"])
def test_an_ordinary_call_passes_on_both(method: str) -> None:
    ensure_bot_call_allowed("prod", method)
    ensure_bot_call_allowed("dev", method)


def test_the_forbidden_set_is_exactly_the_four() -> None:
    assert set(FORBIDDEN_PROD_BOT_METHODS) == {
        "logOut",
        "close",
        "setWebhook",
        "getUpdates",
    }
