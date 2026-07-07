"""Callback data for trainee inline buttons."""

from aiogram.filters.callback_data import CallbackData

from apps.call_bot.models.enums import Disposition


class TraineeAction(CallbackData, prefix="trainee"):
    """All trainee card/batch inline button actions.

    Actions: contact, call, refresh, back, next_batch, disposition,
    disp_ask, disp_back, add_contact, cancel_add
    """

    action: str
    contact_id: int | None = None
    value: Disposition | None = None
