"""Full-flow: CLI confirm blanks the translation draft through the mock server.

Unlike test_text_input_cli.py (which mocks `bot` with AsyncMock), this drives a
REAL aiogram Bot pointed at the FakeTelegramServer, so `send_message_draft`
actually mutates draft state. It proves the fix end-to-end: after the user
confirms, the translation waiting-animation draft is left blanked (zero-width),
not lingering with "Настраиваю ответ.".

The waiting animation is patched to a silent forever-coroutine so the ONLY draft
frame is the fix's blank — keeping the assertion deterministic (no race between
a stray animation frame and the blank). The "animation frame then blank"
overwrite semantics are covered directly in
tests/mock_server/tests/test_message_draft.py.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from unittest.mock import AsyncMock, MagicMock, patch

from libs.flows.text_input_cli import handle_confirm_callback
from libs.services.claude_process_manager import StreamEvent
from tests.mock_server import MockBot

_TID = 42
_ZERO_WIDTH = "​"


async def _silent_animation(bot: object, chat_id: int, draft_id: int) -> None:
    """Stand-in for waiting_animation that emits no frames (cancelled in finally)."""
    while True:
        await asyncio.sleep(3600)


async def test_confirm_blanks_translation_draft_through_mock_server() -> None:
    async def fake_send(tid: int, prompt: str) -> AsyncIterator[StreamEvent]:
        yield StreamEvent(kind="end", text="Uzbek translation")

    cb = AsyncMock()
    cb.from_user = MagicMock()
    cb.from_user.id = _TID
    cb.message = AsyncMock()
    state = AsyncMock()
    state.get_data.return_value = {
        "contact_id": 100,
        "cli_msg_ids": [1, 2],
        "last_normalized_text": "Текст",
        "cli_start_time": 1000.0,
        "correction_count": 0,
        "entry_msg_id": 50,
    }
    pm = AsyncMock()
    pm.send = fake_send

    async with MockBot() as mock:
        with patch(
            "libs.flows.text_input_cli.waiting_animation",
            _silent_animation,
        ):
            result = await handle_confirm_callback(cb, state, mock.bot, pm)

        assert result is not None
        assert result.full_uz == "Uzbek translation"

        # Exactly one draft frame — the blank — and it hides the animation text.
        drafts = mock.chat_state.get_drafts(_TID)
        assert len(drafts) == 1
        assert drafts[0].text == _ZERO_WIDTH

        # The blank is a draft, NOT a real bubble: conversation stays empty.
        assert mock.chat_state.get_conversation(_TID) == []
