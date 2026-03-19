"""Tests for LangMiddleware."""

from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from libs.i18n import _lang_var, _t
from libs.middleware.dispatcher.lang import LangMiddleware


@pytest.fixture
def mw() -> LangMiddleware:
    return LangMiddleware()


def _make_data(language_code: str | None) -> dict[str, Any]:
    """Build middleware data dict with a fake user."""
    if language_code is None:
        return {}
    user = MagicMock()
    user.language_code = language_code
    return {"event_from_user": user}


class TestLangMiddleware:
    @pytest.mark.asyncio
    async def test_uz_language_code_sets_uz(self, mw: LangMiddleware) -> None:
        async def _capture_handler(ev: Any, data: Any) -> None:
            assert _lang_var.get() == "uz"
            return None

        await mw(_capture_handler, MagicMock(), _make_data("uz"))

    @pytest.mark.asyncio
    async def test_uz_UZ_sets_uz(self, mw: LangMiddleware) -> None:
        """language_code 'uz-UZ' should also resolve to uz."""

        async def _capture_handler(ev: Any, data: Any) -> None:
            assert _lang_var.get() == "uz"

        await mw(_capture_handler, MagicMock(), _make_data("uz-UZ"))

    @pytest.mark.asyncio
    async def test_ru_language_code_sets_ru(self, mw: LangMiddleware) -> None:
        async def _capture_handler(ev: Any, data: Any) -> None:
            assert _lang_var.get() == "ru"

        await mw(_capture_handler, MagicMock(), _make_data("ru"))

    @pytest.mark.asyncio
    async def test_en_defaults_to_ru(self, mw: LangMiddleware) -> None:
        async def _capture_handler(ev: Any, data: Any) -> None:
            assert _lang_var.get() == "ru"

        await mw(_capture_handler, MagicMock(), _make_data("en"))

    @pytest.mark.asyncio
    async def test_no_user_defaults_to_ru(self, mw: LangMiddleware) -> None:
        async def _capture_handler(ev: Any, data: Any) -> None:
            assert _lang_var.get() == "ru"

        await mw(_capture_handler, MagicMock(), {})

    @pytest.mark.asyncio
    async def test_none_language_code_defaults_to_ru(self, mw: LangMiddleware) -> None:
        user = MagicMock()
        user.language_code = None

        async def _capture_handler(ev: Any, data: Any) -> None:
            assert _lang_var.get() == "ru"

        await mw(_capture_handler, MagicMock(), {"event_from_user": user})

    @pytest.mark.asyncio
    async def test_contextvar_reset_after_handler(self, mw: LangMiddleware) -> None:
        """ContextVar must be reset after handler completes."""
        original = _lang_var.get()

        await mw(AsyncMock(), MagicMock(), _make_data("uz"))

        assert _lang_var.get() == original

    @pytest.mark.asyncio
    async def test_contextvar_reset_on_error(self, mw: LangMiddleware) -> None:
        """ContextVar must be reset even if handler raises."""
        original = _lang_var.get()

        async def _failing_handler(ev: Any, data: Any) -> None:
            raise ValueError("boom")

        with pytest.raises(ValueError, match="boom"):
            await mw(_failing_handler, MagicMock(), _make_data("uz"))

        assert _lang_var.get() == original

    @pytest.mark.asyncio
    async def test_t_returns_uz_inside_handler(self, mw: LangMiddleware) -> None:
        """_t() returns Uzbek text inside middleware with uz user."""

        async def _capture_handler(ev: Any, data: Any) -> None:
            assert _t(ru="Privet", uz="Salom") == "Salom"

        await mw(_capture_handler, MagicMock(), _make_data("uz"))
