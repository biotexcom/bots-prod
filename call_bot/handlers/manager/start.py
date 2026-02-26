"""Manager /start handler -- launches the manager dialog."""

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message
from aiogram_dialog import DialogManager, StartMode

from call_bot.states.manager import ManagerSG

manager_router = Router(name="manager")


@manager_router.message(CommandStart())
async def cmd_start(message: Message, dialog_manager: DialogManager) -> None:
    """Launch the manager dialog on /start."""
    await dialog_manager.start(ManagerSG.batch_list, mode=StartMode.RESET_STACK)
