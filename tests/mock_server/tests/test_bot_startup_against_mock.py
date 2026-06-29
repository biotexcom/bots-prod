"""End-to-end smoke: production setup_bot_info against the upgraded mock
(Phase S8 Task 1.4). Confirms both RU + UZ profile fields land in
mock_server.tracker.bot_profile after a real-Bot startup call.
"""

from __future__ import annotations

import pytest

from libs.telegram.bot_info import setup_bot_info
from tests.mock_server import MockBot


@pytest.mark.asyncio
async def test_setup_bot_info_populates_profile_for_ru_and_uz() -> None:
    async with MockBot() as mock:
        await setup_bot_info(
            mock.bot,
            name="Test bot",
            description_ru="Описание",
            description_uz="Tavsif",
            short_description_ru="Кратко",
            short_description_uz="Qisqacha",
        )
        profile = mock.tracker.bot_profile
        # `setMyName` is language-neutral by default in our codebase: empty
        # `language_code` lands under the empty-string key.
        assert profile.name.get("") == "Test bot"
        assert profile.description.get("") == "Описание"
        assert profile.description.get("uz") == "Tavsif"
        assert profile.short_description.get("") == "Кратко"
        assert profile.short_description.get("uz") == "Qisqacha"
