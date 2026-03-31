"""Callback data for trainee inline buttons."""

from aiogram.filters.callback_data import CallbackData

from call_bot.models.enums import Disposition


class TraineeAction(CallbackData, prefix="trainee"):
    """All trainee card/batch inline button actions.

    Actions: understood, next_step, contact, call, refresh, back, new_batch, disposition
    """

    action: str
    contact_id: int | None = None
    value: Disposition | None = None
