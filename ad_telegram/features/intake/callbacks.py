"""CallbackData for the ad-intake form. Short prefixes (64-byte budget)."""

from __future__ import annotations

from aiogram.filters.callback_data import CallbackData


class AdStart(CallbackData, prefix="adst"):
    """Tap «📝 Оставить заявку» — begin the form."""


class AdSubmit(CallbackData, prefix="adsb"):
    """Tap «✅ Отправить» on the confirm summary."""


class AdEdit(CallbackData, prefix="aded"):
    """Edit-menu navigation. ``field`` ∈ {menu, name, age, phone, back}."""

    field: str


class AdCancel(CallbackData, prefix="adcn"):
    """Tap «✖️ Отмена» — abort the form, restore the greeting button."""
