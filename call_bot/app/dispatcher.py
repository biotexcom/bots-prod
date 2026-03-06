"""Dispatcher factory — middleware + routers, no dialog setup."""

from aiogram import Dispatcher
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.strategy import FSMStrategy

from call_bot.features import auto_discover
from call_bot.middleware import get_global_middleware


def create_dispatcher(storage: BaseStorage) -> Dispatcher:
    """Build Dispatcher with middleware and routers (no dialog setup)."""
    dp = Dispatcher(
        storage=storage,
        fsm_strategy=FSMStrategy.USER_IN_TOPIC,
    )
    for mw in get_global_middleware():
        dp.update.outer_middleware(mw)
    for router in auto_discover():
        dp.include_router(router)
    return dp
