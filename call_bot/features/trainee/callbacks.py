"""Callback data for trainee inline buttons."""

from aiogram.filters.callback_data import CallbackData


class TraineeAction(CallbackData, prefix="trainee"):
    """All trainee card/batch inline button actions.

    Actions: understood, contact, call, refresh, back, new_batch
    """

    action: str
    contact_id: int | None = None
