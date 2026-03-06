"""Tests for bot description lifecycle templates."""

import dataclasses

import pytest

from libs.bot_info import BotDescriptionTemplates
from libs.i18n import _lang_var


class TestBotDescriptionTemplates:
    def test_is_frozen_dataclass(self) -> None:
        assert dataclasses.is_dataclass(BotDescriptionTemplates)
        assert BotDescriptionTemplates.__dataclass_params__.frozen is True  # type: ignore[attr-defined]

    def test_bot_description_ru(self) -> None:
        token = _lang_var.set("ru")
        try:
            result = BotDescriptionTemplates.bot_description()
            assert isinstance(result, str)
            assert len(result) > 0
        finally:
            _lang_var.reset(token)

    def test_bot_description_uz(self) -> None:
        token = _lang_var.set("uz")
        try:
            result = BotDescriptionTemplates.bot_description()
            assert isinstance(result, str)
            assert len(result) > 0
        finally:
            _lang_var.reset(token)

    def test_bot_name(self) -> None:
        result = BotDescriptionTemplates.bot_name()
        assert result == "Call Bot"

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_short_description(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = BotDescriptionTemplates.short_description()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert len(result) > 0
