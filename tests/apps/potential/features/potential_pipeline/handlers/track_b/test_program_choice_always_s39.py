"""Phase S39 — enter_program_choice with header + handle_program_choice_other."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from apps.potential.features.potential_pipeline.handlers.track_b.program_choice import (
    enter_program_choice,
    handle_program_choice_other,
)
from apps.potential.models.enums import TrackBStageKind


@pytest.fixture()
def _callback() -> MagicMock:
    cb = MagicMock()
    cb.from_user = MagicMock(id=1)
    cb.bot = MagicMock()
    cb.message = MagicMock(message_id=10)
    return cb


async def test_enter_program_choice_renders_header(_callback: MagicMock) -> None:
    state = AsyncMock()
    edit_msg = AsyncMock()
    card_mock = MagicMock()
    card_mock.contact.age = None
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card.return_value = card_mock
    settings = MagicMock()
    with patch(
        "apps.potential.features.potential_pipeline.handlers.track_b.program_choice.build_flow_screen_text",
        return_value="HEADER",
    ):
        await enter_program_choice(
            _callback,
            state,
            contact_id=100,
            card_fetcher=card_fetcher,
            program_type="surrogate",
            edit_message=edit_msg,
            settings=settings,
        )
    edit_msg.assert_called_once()
    call_kwargs = edit_msg.call_args.kwargs
    text = call_kwargs.get("text", "")
    assert "HEADER" in text


async def test_enter_program_choice_passes_program_type_to_keyboard(
    _callback: MagicMock,
) -> None:
    state = AsyncMock()
    edit_msg = AsyncMock()
    card_mock = MagicMock()
    card_mock.contact.age = None
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card.return_value = card_mock
    settings = MagicMock()
    with patch(
        "apps.potential.features.potential_pipeline.handlers.track_b.program_choice.build_flow_screen_text",
        return_value="H",
    ):
        await enter_program_choice(
            _callback,
            state,
            contact_id=100,
            card_fetcher=card_fetcher,
            program_type="surrogate",
            edit_message=edit_msg,
            settings=settings,
        )
    kb = edit_msg.call_args.kwargs.get("reply_markup")
    assert kb is not None
    all_texts = [b.text for row in kb.inline_keyboard for b in row]
    assert any("❓" in t for t in all_texts)


async def test_handle_other_enters_picker_empty_not_retake() -> None:
    callback = MagicMock()
    callback.from_user = MagicMock(id=1)
    state = AsyncMock()
    state.get_data.return_value = {"contact_id": 100}
    card = MagicMock()
    card.analyses.kind = TrackBStageKind.EMPTY
    card_fetcher = AsyncMock()
    with (
        patch(
            "apps.potential.services.safe_fetch.safe_fetch_card",
            new_callable=AsyncMock,
            return_value=card,
        ),
        patch(
            "apps.potential.features.potential_pipeline.handlers.track_b"
            ".program_choice._default_enter_picker",
            new_callable=AsyncMock,
        ) as mock_picker,
    ):
        await handle_program_choice_other(
            callback,
            state,
            card_fetcher=card_fetcher,
        )
        mock_picker.assert_called_once_with(
            callback,
            state,
            100,
            False,
            card=card,
        )


async def test_handle_other_enters_picker_closed_is_retake() -> None:
    callback = MagicMock()
    callback.from_user = MagicMock(id=1)
    state = AsyncMock()
    state.get_data.return_value = {"contact_id": 100}
    card = MagicMock()
    card.analyses.kind = TrackBStageKind.CLOSED_SUCCESS
    card_fetcher = AsyncMock()
    with (
        patch(
            "apps.potential.services.safe_fetch.safe_fetch_card",
            new_callable=AsyncMock,
            return_value=card,
        ),
        patch(
            "apps.potential.features.potential_pipeline.handlers.track_b"
            ".program_choice._default_enter_picker",
            new_callable=AsyncMock,
        ) as mock_picker,
    ):
        await handle_program_choice_other(
            callback,
            state,
            card_fetcher=card_fetcher,
        )
        mock_picker.assert_called_once_with(
            callback,
            state,
            100,
            True,
            card=card,
        )
