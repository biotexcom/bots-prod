"""Phase S9 chain-order contract.

LangMiddleware lives on dp.update.outer_middleware (sets _lang_var BEFORE
event-type dispatch). ContentFilterMiddleware lives on dp.message.outer_middleware
(receives event=Message; data["state"] already populated by built-in
FSMContextMiddleware). Both invariants are asserted here.
"""

import pytest
from aiogram.fsm.storage.memory import MemoryStorage

from libs.middleware import ContentFilterMiddleware
from main import create_dp


@pytest.mark.asyncio(loop_scope="session")
async def test_dp_update_outer_chain_unchanged() -> None:
    """The 4 user middlewares from get_global_middleware() are preserved on
    dp.update.outer_middleware, AFTER aiogram's 3 built-ins
    (ErrorsMiddleware, UserContextMiddleware, FSMContextMiddleware).
    """
    # Arrange + Act
    dp = create_dp(storage=MemoryStorage())
    update_chain = list(dp.update.outer_middleware._middlewares)

    # Assert — built-ins first (3) + our user middleware (4) = 7 total.
    update_types = [type(mw).__name__ for mw in update_chain]
    assert update_types == [
        "ErrorsMiddleware",
        "UserContextMiddleware",
        "FSMContextMiddleware",
        "TelegramErrorMiddleware",
        "LoggingContextMiddleware",
        "LangMiddleware",
        "BehaviourLogMiddleware",
    ], f"unexpected update outer-middleware chain: {update_types}"
    assert all(not isinstance(mw, ContentFilterMiddleware) for mw in update_chain), (
        "ContentFilterMiddleware must NOT be on dp.update "
        "(event would be Update, not Message)"
    )


@pytest.mark.asyncio(loop_scope="session")
async def test_dp_message_outer_chain_includes_content_filter() -> None:
    # Arrange + Act
    dp = create_dp(storage=MemoryStorage())
    message_chain = list(dp.message.outer_middleware._middlewares)

    # Assert — exactly one ContentFilterMiddleware on dp.message.outer_middleware.
    content_filter_count = sum(
        1 for mw in message_chain if isinstance(mw, ContentFilterMiddleware)
    )
    assert content_filter_count == 1, (
        f"expected exactly one ContentFilterMiddleware on dp.message.outer_middleware, "
        f"found {content_filter_count}: {[type(mw).__name__ for mw in message_chain]}"
    )


@pytest.mark.asyncio(loop_scope="session")
async def test_create_dp_stashes_content_filter_for_features() -> None:
    # Arrange + Act
    dp = create_dp(storage=MemoryStorage())

    # Assert — the instance is reachable via dp["content_filter_mw"] for register_all.
    assert isinstance(dp["content_filter_mw"], ContentFilterMiddleware)


@pytest.mark.asyncio(loop_scope="session")
async def test_stashed_instance_is_the_same_as_attached() -> None:
    """Sanity: dp["content_filter_mw"] is the SAME object attached to dp.message."""
    # Arrange + Act
    dp = create_dp(storage=MemoryStorage())
    stashed = dp["content_filter_mw"]
    attached = next(
        mw
        for mw in dp.message.outer_middleware._middlewares
        if isinstance(mw, ContentFilterMiddleware)
    )

    # Assert
    assert stashed is attached
