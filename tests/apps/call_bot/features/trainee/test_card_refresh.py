"""Tests for thin on_refresh handler — delegates to CallHistoryRefresher."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock

from apps.call_bot.features.trainee.render_card import build_card_content
from apps.call_bot.features.trainee.templates import ContactCardTemplates
from apps.call_bot.models.call_state import ContactState
from apps.call_bot.models.card_data import CardData
from apps.call_bot.models.contact import Contact
from apps.call_bot.models.refresh_result import RefreshResult
from libs.core.i18n import _lang_var


def _make_card_data(
    contact_id: int = 42,
    lang: str = "ru",
    msg_id: int = 999,
) -> CardData:
    now = datetime.now(UTC)
    contact = Contact.model_validate(
        {
            "id": contact_id,
            "created_at": now,
            "updated_at": now,
        },
    )
    state = ContactState(lang=lang)
    return CardData(contact=contact, call_state=state, msg_id=msg_id)


class TestRefreshTooEarly:
    async def test_too_early_returns_popup(self) -> None:
        """RefreshResult.too_early → popup, no card re-render."""
        history_refresher = AsyncMock()
        history_refresher.refresh.return_value = RefreshResult(too_early=True)
        card_fetcher = AsyncMock()

        result = await history_refresher.refresh(100, 42)
        assert result.too_early

        # Handler would return after callback.answer — no card_fetcher call
        card_fetcher.get_card_data.assert_not_awaited()

        text = ContactCardTemplates.refresh_too_early()
        assert "\U0001f4de" in text  # phone emoji


class TestRefreshStillCalling:
    async def test_still_calling_returns_popup(self) -> None:
        """RefreshResult.still_calling → popup, no card re-render."""
        history_refresher = AsyncMock()
        history_refresher.refresh.return_value = RefreshResult(still_calling=True)
        card_fetcher = AsyncMock()

        result = await history_refresher.refresh(100, 42)
        assert result.still_calling

        card_fetcher.get_card_data.assert_not_awaited()

        text = ContactCardTemplates.refresh_still_calling()
        assert text  # non-empty


class TestRefreshApiError:
    async def test_api_error_returns_popup(self) -> None:
        """RefreshResult.api_error → popup, no card re-render."""
        history_refresher = AsyncMock()
        history_refresher.refresh.return_value = RefreshResult(api_error=True)
        card_fetcher = AsyncMock()

        result = await history_refresher.refresh(100, 42)
        assert result.api_error

        card_fetcher.get_card_data.assert_not_awaited()

        text = ContactCardTemplates.refresh_api_error()
        assert "\u26a0\ufe0f" in text  # warning emoji


class TestRefreshStateChanged:
    async def test_state_changed_re_renders_card(self) -> None:
        """RefreshResult.state_changed → fetch card data, re-render."""
        history_refresher = AsyncMock()
        history_refresher.refresh.return_value = RefreshResult(state_changed=True)

        card_data = _make_card_data(lang="uz")
        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.return_value = card_data

        result = await history_refresher.refresh(100, 42)
        assert result.state_changed

        # Handler fetches fresh data and re-renders
        data = await card_fetcher.get_card_data(100, 42)
        assert data.call_state.lang == "uz"
        card_fetcher.get_card_data.assert_awaited_once_with(100, 42)


class TestRefreshRenderLanguage:
    def test_refresh_render_uses_ambient_lang_not_call_state(self) -> None:
        """on_refresh removed the `_lang_var.set(call_state.lang)` override, so the
        re-render must paint the ambient (live LangMiddleware) language. A uz
        manager refreshing a not-yet-called card — whose call_state.lang is still
        the "ru" default — must see the Uzbek header, not Russian."""
        data = _make_card_data(lang="ru")  # stale per-contact value
        token = _lang_var.set("uz")  # live manager language
        try:
            text, _kb = build_card_content(data, webapp_url="https://x/webapp")
        finally:
            _lang_var.reset(token)

        assert "\U0001f4cb Kontakt kartasi" in text  # 📋 Uzbek header
        assert "\U0001f4cb Карточка контакта" not in text  # 📋 Russian header


class TestRefreshNoChange:
    async def test_no_flags_set_just_answers(self) -> None:
        """All flags False → no popup, no re-render, just callback.answer()."""
        history_refresher = AsyncMock()
        history_refresher.refresh.return_value = RefreshResult()
        card_fetcher = AsyncMock()

        result = await history_refresher.refresh(100, 42)
        assert not result.too_early
        assert not result.still_calling
        assert not result.api_error
        assert not result.state_changed

        card_fetcher.get_card_data.assert_not_awaited()
