from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

from libs.services.claude_runner import drain_pending_streams
from potential.flows import text_input_cli


async def test_second_correction_feeds_full_history_with_anchor() -> None:
    state = AsyncMock()
    state.get_data.return_value = {
        "contact_id": 42,
        "normalizer_history": [{"in": "пришла сдавать", "out": "Сдала анализы"}],
        "last_normalized_text": "Сдала анализы",
        "correction_count": 1,
    }
    state.get_state.return_value = "SomeSG:waiting_input"
    msg = AsyncMock()
    msg.from_user = MagicMock(id=7)
    msg.text = "добавь дату 5 мая"
    msg.message_id = 1
    bot = AsyncMock()
    mgr = AsyncMock()
    captured: dict[str, str] = {}

    async def _fake_run_once(
        _bot: object, _tid: object, _mgr: object, prompt: str
    ) -> tuple[str, None]:
        captured["prompt"] = prompt
        return "Сдала анализы 5 мая", None

    with patch.object(text_input_cli, "run_once", _fake_run_once):
        await text_input_cli.start_cli_normalization(
            msg, state, bot, mgr, event_context="анализы"
        )
        # drain the fire-and-forget normalization task
        await drain_pending_streams()

    p = captured["prompt"]
    assert "пришла сдавать" in p  # original input survives in history
    assert "Сдала анализы" in p  # prior output survives in history
    assert "ТЕКУЩИЙ ТЕКСТ (правим его):" in p
    assert p.rstrip().endswith("Сдала анализы")  # anchor carries the latest text
