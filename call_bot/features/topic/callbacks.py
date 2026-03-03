"""Callback data factory for topic menu buttons."""

from aiogram.filters.callback_data import CallbackData


class TopicMenuCallback(CallbackData, prefix="topic_menu"):
    """Inline button callback for topic menu actions."""

    action: str


class ManagerActionCallback(CallbackData, prefix="mgr"):
    """Inline button callback for manager management actions."""

    action: str
    manager_id: int = 0
    page: int = 0
