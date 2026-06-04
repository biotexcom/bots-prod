"""Phase B: on_call refuses to dial a contact with no Uzbek number."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock

import pytest

from call_bot.features.trainee.handlers import card as card_mod
from call_bot.features.trainee.templates import ContactCardTemplates
from call_bot.models.call_state import ContactState
from call_bot.models.card_data import CardData
from call_bot.models.contact import Contact
from call_bot.models.contact_phone import ContactPhone


def _phone(phone: str) -> ContactPhone:
    return ContactPhone(
        id=1, contact_id=1, phone=phone, is_primary=True, created_at=datetime.now()
    )


def _contact() -> Contact:
    return Contact.model_validate(
        {"id": 1, "created_at": datetime.now(), "updated_at": datetime.now()}
    )


def _card(phone: str) -> CardData:
    return CardData(
        contact=_contact(),
        call_state=ContactState(),
        msg_id=None,
        phones=[_phone(phone)],
    )


def _card_no_phones() -> CardData:
    return CardData(
        contact=_contact(), call_state=ContactState(), msg_id=None, phones=[]
    )


@pytest.mark.asyncio
async def test_on_call_blocks_when_primary_not_uz() -> None:
    fetcher = AsyncMock()
    fetcher.get_card_data.return_value = _card("+79161234567")
    caller = AsyncMock()
    answer = type("A", (), {"text": None, "show_alert": False})()

    await card_mod.handle_on_call(
        bot=AsyncMock(),
        telegram_id=1,
        contact_id=1,
        callback_answer=answer,
        contact_caller=caller,
        card_fetcher=fetcher,
        webapp_url="http://x",
    )

    caller.call.assert_not_called()
    assert answer.text == ContactCardTemplates.dial_not_uz()
    assert answer.show_alert is False  # transient toast, not a blocking alert


@pytest.mark.asyncio
async def test_on_call_blocks_when_no_phones() -> None:
    # primary_phone([]) returns "" → parse_uz_phone("") is None → guard blocks,
    # no dial attempted on an empty string.
    fetcher = AsyncMock()
    fetcher.get_card_data.return_value = _card_no_phones()
    caller = AsyncMock()
    answer = type("A", (), {"text": None, "show_alert": False})()

    await card_mod.handle_on_call(
        bot=AsyncMock(),
        telegram_id=1,
        contact_id=1,
        callback_answer=answer,
        contact_caller=caller,
        card_fetcher=fetcher,
        webapp_url="http://x",
    )

    caller.call.assert_not_called()
    assert answer.text == ContactCardTemplates.dial_not_uz()


@pytest.mark.asyncio
async def test_on_call_dials_when_primary_is_uz() -> None:
    fetcher = AsyncMock()
    fetcher.get_card_data.return_value = _card("+998901234567")
    caller = AsyncMock()
    caller.call.return_value = ContactState(started_at=123.0)
    answer = type("A", (), {"text": None, "show_alert": False})()

    await card_mod.handle_on_call(
        bot=AsyncMock(),
        telegram_id=1,
        contact_id=1,
        callback_answer=answer,
        contact_caller=caller,
        card_fetcher=fetcher,
        webapp_url="http://x",
    )

    caller.call.assert_called_once_with(1, 1, "+998901234567")
    assert answer.text == ContactCardTemplates.call_initiated()


@pytest.mark.asyncio
async def test_on_call_dials_when_primary_is_uz_landline() -> None:
    # Regression: a UZ city/regional (landline) number is dialable — no false
    # "not Uzbek" popup. parse_uz_phone no longer filters by number type.
    fetcher = AsyncMock()
    fetcher.get_card_data.return_value = _card("+998712007007")
    caller = AsyncMock()
    caller.call.return_value = ContactState(started_at=123.0)
    answer = type("A", (), {"text": None, "show_alert": False})()

    await card_mod.handle_on_call(
        bot=AsyncMock(),
        telegram_id=1,
        contact_id=1,
        callback_answer=answer,
        contact_caller=caller,
        card_fetcher=fetcher,
        webapp_url="http://x",
    )

    caller.call.assert_called_once_with(1, 1, "+998712007007")
    assert answer.text == ContactCardTemplates.call_initiated()


@pytest.mark.asyncio
async def test_on_call_dials_but_no_popup_when_not_started() -> None:
    # Call object created but not started (started_at None) → dialed, no popup.
    fetcher = AsyncMock()
    fetcher.get_card_data.return_value = _card("+998901234567")
    caller = AsyncMock()
    caller.call.return_value = ContactState()  # started_at defaults None
    answer = type("A", (), {"text": None, "show_alert": False})()

    await card_mod.handle_on_call(
        bot=AsyncMock(),
        telegram_id=1,
        contact_id=1,
        callback_answer=answer,
        contact_caller=caller,
        card_fetcher=fetcher,
        webapp_url="http://x",
    )

    caller.call.assert_called_once_with(1, 1, "+998901234567")
    assert answer.text is None
